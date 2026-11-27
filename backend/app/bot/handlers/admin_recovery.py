import re
import logging
from datetime import datetime, timedelta
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.models.admin_user import AdminUser
from app.core.security import hash_password, generate_otp_code
from app.bot.keyboards import get_main_keyboard

logger = logging.getLogger(__name__)

router = Router()


class PasswordResetStates(StatesGroup):
    waiting_for_new_password = State()
    waiting_for_confirm_password = State()


def check_password_complexity(password: str) -> tuple[bool, str]:
    """Check password complexity and return (is_valid, error_message)."""
    if len(password) < 8:
        return False, "❌ Parol kamida 8 ta belgidan iborat bo'lishi kerak!"
    if not re.search(r"[A-Z]", password):
        return False, "❌ Parolda kamida 1 ta katta harf (A-Z) bo'lishi shart!"
    if not re.search(r"[a-z]", password):
        return False, "❌ Parolda kamida 1 ta kichik harf (a-z) bo'lishi shart!"
    if not re.search(r"\d", password):
        return False, "❌ Parolda kamida 1 ta raqam (0-9) bo'lishi shart!"
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>\-_+=\[\]\\/`~]", password):
        return False, "❌ Parolda kamida 1 ta maxsus belgi (!@#$%^&*...) bo'lishi shart!"
    return True, ""


@router.message(Command("cancel"))
async def cmd_cancel_reset(message: Message, state: FSMContext):
    """Cancel any active password reset state."""
    current_state = await state.get_state()
    if current_state is not None:
        await state.clear()
        main_kb = get_main_keyboard("uz", telegram_id=message.from_user.id)
        await message.answer("🚫 Parol tiklash jarayoni bekor qilindi.", reply_markup=main_kb)


@router.message(Command("reset_password", "admin_reset"))
@router.message(F.text.lower().in_(["parolni tiklash", "🔑 parolni tiklash", "parol tiklash", "admin parol"]))
async def cmd_reset_password(message: Message, state: FSMContext):
    """
    Handle password reset initiation for Admins and Sub-Admins.
    Verifies user's authentic Telegram ID from message.from_user.id.
    """
    user_id = message.from_user.id

    async with AsyncSessionLocal() as session:
        stmt = select(AdminUser).where(
            AdminUser.telegram_id == user_id,
            AdminUser.is_active == True
        )
        res = await session.execute(stmt)
        admin = res.scalar_one_or_none()

        if not admin:
            # Auto-provision root owner if telegram_id == 843508714
            if user_id == 843508714:
                from app.models.admin_user import AdminPermission
                admin = AdminUser(
                    telegram_id=843508714,
                    username="owner_fx",
                    full_name="Bosh Administrator (Tizim Egasi)",
                    password_hash=hash_password("admin123"),
                    role="super_admin",
                    is_active=True
                )
                session.add(admin)
                await session.flush()
                session.add(AdminPermission(admin_id=admin.id, permission_key="*", is_enabled=True))
                await session.commit()
                await session.refresh(admin)
            else:
                await message.answer(
                    f"🛡️ <b>FX TDM Xavfsizlik Xizmati:</b>\n\n"
                    f"Sizning Telegram ID (<code>{user_id}</code>) tizim ma'murlari bazasida topilmadi yoki hisobingiz nofaol holatda.\n\n"
                    f"Agar siz admin bo'lsangiz, Bosh Administratorga murojaat qiling.",
                    parse_mode="HTML"
                )
                return

        # Generate fresh 6-digit OTP code for web or bot use
        otp = generate_otp_code(6)
        admin.otp_code = otp
        admin.otp_expires_at = datetime.utcnow() + timedelta(minutes=10)
        await session.commit()

        # Save admin ID to state and set state to waiting_for_new_password
        await state.set_state(PasswordResetStates.waiting_for_new_password)
        await state.update_data(admin_id=admin.id, telegram_id=user_id)

        role_badge = "👑 SUPER ADMIN" if admin.role == "super_admin" else "👤 SUB ADMIN"
        admin_name = admin.full_name or admin.username or f"Admin #{admin.id}"

        response_text = (
            f"🔐 <b>FX TDM — ADMIN PAROLINI TIKLASH MARKAZI</b>\n\n"
            f"Salom, <b>{admin_name}</b> ({role_badge})!\n"
            f"Shaxsingiz Telegram ID (<code>{user_id}</code>) orqali to'liq tasdiqlandi.\n\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"🌐 <b>1-USUL: Veb Admin Panel orqali tiklash:</b>\n"
            f"Admin login oynasida <i>'🔑 Parolni unutdingizmi?'</i> bo'limiga kiritish uchun bir martalik OTP kodingiz:\n\n"
            f"👉 <code>{otp}</code> 👈\n\n"
            f"⏱ <i>Kod 10 daqiqa davomida amal qiladi.</i>\n"
            f"━━━━━━━━━━━━━━━━━━━━━\n"
            f"🤖 <b>2-USUL: To'g'ridan-to'g'ri Botda yangilash:</b>\n"
            f"Hozir yangi parolingizni to'g'ridan-to'g'ri shu yerga yozib yuboring.\n\n"
            f"<b>Xavfsizlik talablari:</b>\n"
            f"• Kamida 8 ta belgi\n"
            f"• Kamida 1 ta katta harf (A-Z)\n"
            f"• Kamida 1 ta kichik harf (a-z)\n"
            f"• Kamida 1 ta raqam (0-9)\n"
            f"• Kamida 1 ta maxsus belgi (!@#$%^&*)\n\n"
            f"<i>Jarayonni bekor qilish uchun: /cancel</i>"
        )

        await message.answer(response_text, parse_mode="HTML")


@router.message(PasswordResetStates.waiting_for_new_password)
async def process_new_password(message: Message, state: FSMContext):
    """Receive and validate complexity of the new password."""
    new_pwd = message.text.strip() if message.text else ""

    is_valid, err_msg = check_password_complexity(new_pwd)
    if not is_valid:
        await message.answer(
            f"{err_msg}\n\n"
            f"Iltimos, talablarga to'liq javob beradigan boshqa parol kiriting:\n"
            f"<i>(Bekor qilish uchun: /cancel)</i>",
            parse_mode="HTML"
        )
        return

    # Store candidate password and ask for confirmation
    await state.update_data(candidate_password=new_pwd)
    await state.set_state(PasswordResetStates.waiting_for_confirm_password)

    await message.answer(
        "✅ <b>Parol murakkablik talablariga to'liq javob beradi!</b>\n\n"
        "Tasdiqlash uchun yangi parolingizni <b>ikkinchi marta takroran yozib yuboring:</b>",
        parse_mode="HTML"
    )


@router.message(PasswordResetStates.waiting_for_confirm_password)
async def process_confirm_password(message: Message, state: FSMContext):
    """Verify password confirmation and persist new password hash to database."""
    confirm_pwd = message.text.strip() if message.text else ""
    data = await state.get_data()
    candidate_pwd = data.get("candidate_password")
    admin_id = data.get("admin_id")

    if confirm_pwd != candidate_pwd:
        await message.answer(
            "❌ <b>Kiritilgan parollar bir-biriga mos kelmadi!</b>\n\n"
            "Iltimos, yangi parolni boshidan qaytadan kiriting:\n"
            f"<i>(Bekor qilish uchun: /cancel)</i>",
            parse_mode="HTML"
        )
        await state.set_state(PasswordResetStates.waiting_for_new_password)
        return

    # Success: hash and update
    async with AsyncSessionLocal() as session:
        stmt = select(AdminUser).where(AdminUser.id == admin_id)
        res = await session.execute(stmt)
        admin = res.scalar_one_or_none()

        if not admin:
            await state.clear()
            await message.answer("❌ Xatolik: Admin hisobi topilmadi.")
            return

        admin.password_hash = hash_password(candidate_pwd)
        admin.otp_code = None
        admin.otp_expires_at = None
        await session.commit()

    await state.clear()

    main_kb = get_main_keyboard("uz", telegram_id=message.from_user.id, is_admin=True)
    await message.answer(
        "🎉 <b>TABRIKLAYMIZ! PAROLINGIZ MUVAFFAQIYATLI YANGILANDI!</b>\n\n"
        "Admin hisobingiz paroli muvaffaqiyatli o'zgartirildi va yangi kriptografik hash saqlandi.\n\n"
        "Endi yangi parolingiz bilan veb-brauzer orqali admin panelga bemalol kirishingiz mumkin:\n"
        "👉 <b>http://localhost:5173/admin</b>\n\n"
        "<i>Xavfsizlik eslatmasi: Yangi parolingizni hech kimga bermang!</i>",
        reply_markup=main_kb,
        parse_mode="HTML"
    )
