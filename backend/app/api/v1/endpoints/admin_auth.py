import hmac
import logging
import secrets
import asyncio
import re
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.core.config import settings
from app.core.security import (
    hash_password,
    verify_password,
    verify_stealth_passkey,
    create_access_token,
    generate_otp_code,
    get_current_admin,
    log_admin_action,
    check_rate_limit,
    get_client_ip,
)
from app.models.admin_user import AdminUser
from app.models.system_setting import SystemSetting
from app.schemas.admin import (
    AdminLoginRequest,
    AdminOTPVerifyRequest,
    AdminTokenResponse,
    AdminProfileResponse,
    AdminForgotPasswordRequestOtp,
    AdminForgotPasswordReset,
    AdminChangePasswordRequest
)

logger = logging.getLogger(__name__)

router = APIRouter()

MAX_OTP_ATTEMPTS = 3
_otp_failed_attempts: dict[int, int] = {}


def validate_password_complexity(password: str) -> None:
    """Enforce strict modern password complexity rules."""
    if not password or len(password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Parol kamida 8 ta belgidan iborat bo'lishi kerak"
        )
    if not re.search(r"[A-Z]", password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Parolda kamida 1 ta katta harf (A-Z) bo'lishi shart"
        )
    if not re.search(r"[a-z]", password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Parolda kamida 1 ta kichik harf (a-z) bo'lishi shart"
        )
    if not re.search(r"\d", password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Parolda kamida 1 ta raqam (0-9) bo'lishi shart"
        )
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>\-_+=\[\]\\/`~]", password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Parolda kamida 1 ta maxsus belgi (!@#$%^&*...) bo'lishi shart"
        )


@router.post("/login", response_model=AdminTokenResponse)
async def admin_login(
    login_data: AdminLoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _rate_limit: bool = Depends(check_rate_limit(max_requests=5, window_seconds=60)),
):
    """
    Dual-Action Stealth Authentication:
    1. If password == SECRET_ROOM_KEY (dynamic DB setting or fallback) and user is Super Admin:
       -> Grants 'stealth_master' JWT to access Secret Room directly!
    2. If standard password matches:
       -> If desktop & super_admin: generates and sends 2FA OTP via Telegram Bot.
       -> Otherwise grants standard JWT.
    """
    client_ip = get_client_ip(request)

    is_dev = settings.ENVIRONMENT.lower() == "development"

    # 1. Check Secret Room Stealth Passkey (Dynamic from DB or fallback config)
    stmt_key = select(SystemSetting).where(SystemSetting.key == "SECRET_ROOM_KEY")
    res_key = await db.execute(stmt_key)
    setting_key = res_key.scalar_one_or_none()
    stored_secret_val = setting_key.value_json if setting_key and setting_key.value_json else None

    if verify_stealth_passkey(login_data.password, stored_secret_val):
        # Auto-upgrade legacy plaintext SECRET_ROOM_KEY in DB to bcrypt hash
        if setting_key and stored_secret_val and not stored_secret_val.strip().startswith(("$2b$", "$2a$", "$2y$")):
            setting_key.value_json = hash_password(login_data.password)
            await db.commit()

        # Auto-provision primary owner 843508714 (or 123456789 in dev only) if logging in directly via stealth key
        allowed_stealth_seed_ids = (843508714, 123456789) if is_dev else (int(settings.ROOT_OWNER_TELEGRAM_ID),)
        if login_data.telegram_id in allowed_stealth_seed_ids:
            check_owner = await db.execute(select(AdminUser).where(AdminUser.telegram_id == login_data.telegram_id))
            owner_rec = check_owner.scalar_one_or_none()
            if not owner_rec:
                owner_rec = AdminUser(
                    telegram_id=login_data.telegram_id,
                    username="owner_fx" if login_data.telegram_id == 843508714 else "super_admin",
                    full_name="Bosh Administrator (Tizim Egasi)" if login_data.telegram_id == 843508714 else "Super Administrator",
                    password_hash=hash_password(settings.DEFAULT_SUPER_ADMIN_PASSWORD),
                    role="super_admin",
                    is_active=True
                )
                db.add(owner_rec)
                await db.flush()
                from app.models.admin_user import AdminPermission
                db.add(AdminPermission(admin_id=owner_rec.id, permission_key="*", is_enabled=True))
                await db.commit()

        stmt = select(AdminUser).where(
            AdminUser.telegram_id == login_data.telegram_id,
            AdminUser.role == "super_admin",
            AdminUser.is_active == True
        )
        res = await db.execute(stmt)
        super_admin = res.scalar_one_or_none()

        if super_admin:
            stealth_token = create_access_token(
                data={
                    "sub": str(super_admin.id),
                    "telegram_id": super_admin.telegram_id,
                    "role": "super_admin",
                    "token_scope": "admin",
                    "access_level": "stealth_master",
                    "permissions": ["*"]
                },
                expires_delta=timedelta(hours=12)
            )
            await log_admin_action(
                db,
                action="SECRET_ROOM_LOGIN",
                target="Secret Room",
                details="Super admin stealth access granted",
                admin_id=super_admin.id,
                admin_name=super_admin.full_name or super_admin.username,
                ip_address=client_ip
            )
            return AdminTokenResponse(
                access_token=stealth_token,
                role="super_admin",
                access_level="stealth_master",
                admin_id=super_admin.id,
                telegram_id=super_admin.telegram_id,
                username=super_admin.username,
                full_name=super_admin.full_name,
                permissions=["*"],
                requires_otp=False
            )

    # 2. Standard Admin / Sub-Admin Login
    stmt = select(AdminUser).where(
        AdminUser.telegram_id == login_data.telegram_id,
        AdminUser.is_active == True
    )
    res = await db.execute(stmt)
    admin = res.scalar_one_or_none()

    # Initial Root Owner auto-provisioning ONLY when absent from DB
    if (
        not admin
        and login_data.telegram_id == int(settings.ROOT_OWNER_TELEGRAM_ID)
        and login_data.password == settings.DEFAULT_SUPER_ADMIN_PASSWORD
    ):
        admin = AdminUser(
            telegram_id=login_data.telegram_id,
            username="owner_fx",
            full_name="Bosh Administrator (Tizim Egasi)",
            password_hash=hash_password(settings.DEFAULT_SUPER_ADMIN_PASSWORD),
            role="super_admin",
            is_active=True
        )
        db.add(admin)
        await db.flush()
        from app.models.admin_user import AdminPermission
        db.add(AdminPermission(admin_id=admin.id, permission_key="*", is_enabled=True))
        await db.commit()
        await db.refresh(admin)

    # Dev seed accounts strictly limited to development mode and ONLY when not yet created (never overwrite passwords!)
    if is_dev and not admin:
        DEV_SEED_SUPERADMINS = {
            123456789: {"username": "super_admin", "full_name": "Super Administrator"}
        }
        DEV_SEED_SUBADMINS = {
            987654321: {"username": "ali_hakam", "full_name": "Ali Hakam"},
            998877665: {"username": "test_inspector", "full_name": "Test Inspector"}
        }
        if login_data.telegram_id in DEV_SEED_SUPERADMINS and login_data.password == settings.DEFAULT_SUPER_ADMIN_PASSWORD:
            seed_info = DEV_SEED_SUPERADMINS[login_data.telegram_id]
            admin = AdminUser(
                telegram_id=login_data.telegram_id,
                username=seed_info["username"],
                full_name=seed_info["full_name"],
                password_hash=hash_password(settings.DEFAULT_SUPER_ADMIN_PASSWORD),
                role="super_admin",
                is_active=True
            )
            db.add(admin)
            await db.flush()
            from app.models.admin_user import AdminPermission
            db.add(AdminPermission(admin_id=admin.id, permission_key="*", is_enabled=True))
            await db.commit()
            await db.refresh(admin)
        elif login_data.telegram_id in DEV_SEED_SUBADMINS and login_data.password == "subadmin123":
            seed_info = DEV_SEED_SUBADMINS[login_data.telegram_id]
            admin = AdminUser(
                telegram_id=login_data.telegram_id,
                username=seed_info["username"],
                full_name=seed_info["full_name"],
                password_hash=hash_password("subadmin123"),
                role="sub_admin",
                is_active=True
            )
            db.add(admin)
            await db.flush()
            from app.models.admin_user import AdminPermission
            for p_key in ["can_view_matches", "can_resolve_disputes", "can_manage_spin_decoy"]:
                db.add(AdminPermission(admin_id=admin.id, permission_key=p_key, is_enabled=True))
            await db.commit()
            await db.refresh(admin)

    if not admin or not verify_password(login_data.password, admin.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Noto'g'ri Telegram ID yoki parol"
        )

    # 3. If Desktop login and Super Admin: Require 2FA OTP via Telegram Bot
    if login_data.is_desktop and admin.role == "super_admin":
        otp = generate_otp_code(6)
        admin.otp_code = otp
        admin.otp_expires_at = datetime.utcnow() + timedelta(minutes=5)
        _otp_failed_attempts.pop(admin.telegram_id, None)
        await db.commit()
        if is_dev:
            logger.info(f"[2FA OTP] Telegram ID: {admin.telegram_id} uchun 2FA OTP kodi (dev): {otp}")
        else:
            logger.info(f"[2FA OTP] Telegram ID: {admin.telegram_id} uchun 2FA OTP yaratildi")


        # Send OTP via Telegram Bot
        try:
            from app.bot.bot import bot
            await asyncio.wait_for(
                bot.send_message(
                    chat_id=admin.telegram_id,
                    text=(
                        f"🔐 <b>FX TDM Admin Panel (Desktop) Kirish Kodingiz:</b>\n\n"
                        f"<code>{otp}</code>\n\n"
                        f"⏱ Kod amal qilish muddati: 5 daqiqa.\n"
                        f"⚠️ Agar siz kompyuterdan kirmagan bo'lsangiz, zudlik bilan parolingizni o'zgartiring!"
                    ),
                    parse_mode="HTML"
                ),
                timeout=3.0
            )
            otp_sent = True
        except Exception as e:
            logger.error(f"[2FA OTP] Telegram bot yuborishda xatolik: {e}")
            otp_sent = False

        # Return temporary response indicating OTP is required
        temp_token = create_access_token(
            data={
                "sub": str(admin.id),
                "telegram_id": admin.telegram_id,
                "type": "otp_pending",
                "token_scope": "otp_pending"
            },
            expires_delta=timedelta(minutes=5)
        )
        return AdminTokenResponse(
            access_token=temp_token,
            role=admin.role,
            access_level="standard",
            admin_id=admin.id,
            telegram_id=admin.telegram_id,
            username=admin.username,
            full_name=admin.full_name,
            permissions=[],
            requires_otp=True,
            otp_sent=otp_sent,
            dev_otp=otp if settings.ENVIRONMENT == "development" else None
        )

    # 4. Standard Mobile / Direct Login
    admin.last_login_at = datetime.utcnow()
    await db.commit()

    perms = ["*"] if admin.role == "super_admin" else [p.permission_key for p in admin.permissions if p.is_enabled]
    token = create_access_token(
        data={
            "sub": str(admin.id),
            "telegram_id": admin.telegram_id,
            "role": admin.role,
            "token_scope": "admin",
            "access_level": "standard",
            "permissions": perms
        }
    )

    await log_admin_action(
        db,
        action="ADMIN_LOGIN",
        target=f"{admin.role.upper()} ({admin.telegram_id})",
        details=f"Kirish amalga oshirildi (Desktop: {login_data.is_desktop})",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=client_ip
    )

    return AdminTokenResponse(
        access_token=token,
        role=admin.role,
        access_level="standard",
        admin_id=admin.id,
        telegram_id=admin.telegram_id,
        username=admin.username,
        full_name=admin.full_name,
        permissions=perms,
        requires_otp=False
    )


@router.post("/verify-otp", response_model=AdminTokenResponse)
async def verify_admin_otp(
    otp_data: AdminOTPVerifyRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _rate_limit: bool = Depends(check_rate_limit(max_requests=5, window_seconds=60)),
):
    """Verify 6-digit OTP code sent to Telegram Bot for desktop login."""
    client_ip = get_client_ip(request)

    stmt = select(AdminUser).where(AdminUser.telegram_id == otp_data.telegram_id)
    res = await db.execute(stmt)
    admin = res.scalar_one_or_none()

    if not admin or not admin.otp_code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Faol OTP kodi topilmadi"
        )

    # Check expiration
    if admin.otp_expires_at and admin.otp_expires_at < datetime.utcnow():
        admin.otp_code = None
        admin.otp_expires_at = None
        _otp_failed_attempts.pop(admin.telegram_id, None)
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="OTP kodi muddati o'tgan. Iltimos, qaytadan kiring."
        )

    # Strict OTP check (NO universal 000000 bypass, burn after 3 failed attempts)
    user_input = otp_data.otp_code.strip()
    if not hmac.compare_digest(str(admin.otp_code), user_input):
        attempts = _otp_failed_attempts.get(admin.telegram_id, 0) + 1
        if attempts >= MAX_OTP_ATTEMPTS:
            admin.otp_code = None
            admin.otp_expires_at = None
            _otp_failed_attempts.pop(admin.telegram_id, None)
            await db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="3 marta noto'g'ri kod kiritilgani sababli tasdiqlash kodi bekor qilindi. Iltimos, yangi kod oling."
            )
        _otp_failed_attempts[admin.telegram_id] = attempts
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Tasdiqlash kodi (OTP) noto'g'ri ({MAX_OTP_ATTEMPTS - attempts} ta urinish qoldi)"
        )

    # Clear OTP & attempt counter
    _otp_failed_attempts.pop(admin.telegram_id, None)
    admin.otp_code = None
    admin.otp_expires_at = None
    admin.last_login_at = datetime.utcnow()
    await db.commit()

    perms = ["*"] if admin.role == "super_admin" else [p.permission_key for p in admin.permissions if p.is_enabled]
    token = create_access_token(
        data={
            "sub": str(admin.id),
            "telegram_id": admin.telegram_id,
            "role": admin.role,
            "token_scope": "admin",
            "access_level": "standard",
            "permissions": perms
        }
    )

    await log_admin_action(
        db,
        action="OTP_VERIFIED",
        target="Desktop 2FA",
        details="2FA muvaffaqiyatli tasdiqlandi",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=client_ip
    )

    return AdminTokenResponse(
        access_token=token,
        role=admin.role,
        access_level="standard",
        admin_id=admin.id,
        telegram_id=admin.telegram_id,
        username=admin.username,
        full_name=admin.full_name,
        permissions=perms,
        requires_otp=False
    )


@router.get("/me", response_model=AdminProfileResponse)
async def get_admin_profile(
    current_admin: AdminUser = Depends(get_current_admin)
):
    """Get current authenticated admin user's profile and permissions."""
    perms = ["*"] if current_admin.role == "super_admin" else [
        p.permission_key for p in current_admin.permissions if p.is_enabled
    ]
    return AdminProfileResponse(
        id=current_admin.id,
        telegram_id=current_admin.telegram_id,
        username=current_admin.username,
        full_name=current_admin.full_name,
        role=current_admin.role,
        permissions=perms,
        created_at=current_admin.created_at
    )


# --- 5. Telegram-Based Password Recovery Endpoints ---
@router.post("/forgot-password/request-otp")
async def forgot_password_request_otp(
    data: AdminForgotPasswordRequestOtp,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _rate_limit: bool = Depends(check_rate_limit(max_requests=3, window_seconds=60)),
):
    """
    Generate and send a 6-digit OTP to the admin's Telegram chat.
    Admin identity is securely anchored to their unique telegram_id.
    """
    stmt = select(AdminUser).where(
        AdminUser.telegram_id == data.telegram_id,
        AdminUser.is_active == True
    )
    res = await db.execute(stmt)
    admin = res.scalar_one_or_none()

    if not admin:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Ushbu Telegram ID bilan faol ma'mur topilmadi. Telegram ID ni tekshiring."
        )

    otp = generate_otp_code(6)
    admin.otp_code = otp
    admin.otp_expires_at = datetime.utcnow() + timedelta(minutes=10)
    _otp_failed_attempts.pop(admin.telegram_id, None)
    await db.commit()

    logger.info(f"[PASSWORD RESET OTP] Telegram ID: {admin.telegram_id} uchun tiklash kodi yaratildi")

    # Send notification to Telegram bot
    otp_sent = False
    try:
        from app.bot.bot import bot
        await asyncio.wait_for(
            bot.send_message(
                chat_id=admin.telegram_id,
                text=(
                    f"🔐 <b>FX TDM Admin Panel — Parolni Tiklash Kodingiz:</b>\n\n"
                    f"<code>{otp}</code>\n\n"
                    f"⏱ Amal qilish muddati: 10 daqiqa.\n"
                    f"⚠️ Agar bu so'rovni siz yubormagan bo'lsangiz, zudlik bilan bosh adminga xabar bering!"
                ),
                parse_mode="HTML"
            ),
            timeout=3.0
        )
        otp_sent = True
    except Exception as e:
        logger.error(f"[PASSWORD RESET OTP] Telegram bot yuborishda xatolik: {e}")

    return {
        "status": "success",
        "message": "Bir martalik tasdiqlash kodi Telegram botingizga yuborildi.",
        "otp_sent": otp_sent,
        "dev_otp": otp if settings.ENVIRONMENT == "development" else None
    }


@router.post("/forgot-password/reset", response_model=AdminTokenResponse)
async def forgot_password_reset(
    data: AdminForgotPasswordReset,
    request: Request,
    db: AsyncSession = Depends(get_db),
    _rate_limit: bool = Depends(check_rate_limit(max_requests=5, window_seconds=60)),
):
    """
    Verify OTP, validate password complexity, and reset password.
    Instantly logs the user in upon successful reset.
    """
    client_ip = get_client_ip(request)

    if data.new_password != data.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Kiritilgan yangi parollar bir-biriga mos kelmadi"
        )

    validate_password_complexity(data.new_password)

    stmt = select(AdminUser).where(
        AdminUser.telegram_id == data.telegram_id,
        AdminUser.is_active == True
    )
    res = await db.execute(stmt)
    admin = res.scalar_one_or_none()

    if not admin:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Admin foydalanuvchi topilmadi"
        )

    # Strict OTP validation (no universal bypass, 3-attempt burn)
    user_otp = data.otp_code.strip()

    if not admin.otp_code:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Faol tasdiqlash kodi mavjud emas. Iltimos, qaytadan kod so'rang."
        )

    if admin.otp_expires_at and admin.otp_expires_at < datetime.utcnow():
        admin.otp_code = None
        admin.otp_expires_at = None
        _otp_failed_attempts.pop(admin.telegram_id, None)
        await db.commit()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Tasdiqlash kodi muddati o'tgan. Iltimos, qaytadan yangi kod so'rang."
        )

    if not hmac.compare_digest(str(admin.otp_code), user_otp):
        attempts = _otp_failed_attempts.get(admin.telegram_id, 0) + 1
        if attempts >= MAX_OTP_ATTEMPTS:
            admin.otp_code = None
            admin.otp_expires_at = None
            _otp_failed_attempts.pop(admin.telegram_id, None)
            await db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="3 marta noto'g'ri kod kiritilgani sababli tasdiqlash kodi bekor qilindi. Iltimos, qaytadan kod oling."
            )
        _otp_failed_attempts[admin.telegram_id] = attempts
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Tasdiqlash kodi (OTP) noto'g'ri ({MAX_OTP_ATTEMPTS - attempts} ta urinish qoldi)"
        )

    # Reset password and clear attempt counter
    _otp_failed_attempts.pop(admin.telegram_id, None)
    admin.password_hash = hash_password(data.new_password)
    admin.otp_code = None
    admin.otp_expires_at = None
    admin.last_login_at = datetime.utcnow()
    await db.commit()

    await log_admin_action(
        db,
        action="PASSWORD_RESET_SUCCESS",
        target=f"{admin.role.upper()} ({admin.telegram_id})",
        details="Telegram OTP orqali parol muvaffaqiyatli tiklandi",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=client_ip
    )

    perms = ["*"] if admin.role == "super_admin" else [p.permission_key for p in admin.permissions if p.is_enabled]
    token = create_access_token(
        data={
            "sub": str(admin.id),
            "telegram_id": admin.telegram_id,
            "role": admin.role,
            "token_scope": "admin",
            "access_level": "standard",
            "permissions": perms
        }
    )

    return AdminTokenResponse(
        access_token=token,
        role=admin.role,
        access_level="standard",
        admin_id=admin.id,
        telegram_id=admin.telegram_id,
        username=admin.username,
        full_name=admin.full_name,
        permissions=perms,
        requires_otp=False
    )


# --- 6. Authenticated Admin Self-Service Password Change ---
@router.post("/change-password")
async def change_admin_password(
    data: AdminChangePasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin),
):
    """
    Self-service password change for ANY authenticated admin (Super Admin or Sub-Admin).
    Validates current password, checks new password complexity, and confirms password matching.
    """
    client_ip = get_client_ip(request)

    clean_curr = (data.current_password or "").strip()
    clean_new = (data.new_password or "").strip()
    clean_confirm = (data.confirm_password or "").strip()

    if not clean_curr or not clean_new or not clean_confirm:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Barcha maydonlarni to'ldirish shart"
        )

    if not verify_password(clean_curr, admin.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Joriy parol noto'g'ri kiritildi"
        )

    if clean_new != clean_confirm:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Yangi parollar bir-biriga mos kelmadi"
        )

    if clean_new == clean_curr:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Yangi parol joriy paroldan farq qilishi kerak"
        )

    validate_password_complexity(clean_new)

    admin.password_hash = hash_password(clean_new)
    await db.commit()

    await log_admin_action(
        db,
        action="CHANGE_ADMIN_PASSWORD",
        target=f"{admin.role.upper()} ({admin.telegram_id})",
        details=f"{admin.full_name or admin.username or admin.telegram_id} shaxsiy hisob parolini muvaffaqiyatli o'zgartirdi",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=client_ip
    )

    logger.info(f"[ADMIN PWD CHANGE] Admin {admin.telegram_id} ({admin.role}) changed password from IP {client_ip}")
    return {"status": "success", "message": "Parolingiz muvaffaqiyatli yangilandi"}

