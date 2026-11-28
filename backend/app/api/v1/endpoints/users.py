import asyncio
import time
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, or_, func
from sqlalchemy.ext.asyncio import AsyncSession
from typing import List, Optional

from app.db.session import get_db
from app.models.user import User
from app.models.admin_user import AdminUser
from app.core.config import settings
from app.schemas.user import (
    TelegramAuthRequest,
    UserOnboardingRequest,
    UserUpdateRequest,
    UserResponse,
    AuthResponse,
    LeaderboardUserResponse,
)
from app.schemas.referral import (
    UserReferralOverviewResponse,
    MilestoneClaimResponse,
)
from app.services.referral_service import referral_service
from app.core.security import (
    validate_telegram_init_data,
    create_access_token,
    get_current_user,
    get_current_user_optional,
    check_rate_limit,
)

router = APIRouter()


@router.post("/auth", response_model=AuthResponse)
async def authenticate_user(
    auth_data: TelegramAuthRequest,
    db: AsyncSession = Depends(get_db),
    _rate_limit: bool = Depends(check_rate_limit(max_requests=25, window_seconds=60))
):
    """
    Authenticate or register user via Telegram initData.
    Issues a signed Player JWT Bearer token upon valid HMAC-SHA256 signature.
    """
    telegram_id = auth_data.telegram_id
    username = auth_data.username
    raw_start_param = auth_data.start_param
    is_dev = settings.ENVIRONMENT == "development"

    # Validate init_data if provided
    if auth_data.init_data:
        try:
            validated = validate_telegram_init_data(auth_data.init_data)
            tg_user = validated.get("user", {})
            telegram_id = tg_user.get("id", telegram_id)
            username = tg_user.get("username", username)
            if not raw_start_param:
                raw_start_param = validated.get("start_param")
        except ValueError as e:
            # In production, strict HMAC-SHA256 is enforced
            if not is_dev:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail=f"Telegram initData tekshiruvidan o'tmadi: {str(e)}"
                )
    elif not is_dev:
        # Require init_data in production to prevent impersonation
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Telegram initData talab qilinadi (Avtorizatsiya rad etildi)"
        )

    if not telegram_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="telegram_id or valid init_data required"
        )

    # Check if user is registered in AdminUser table or hardcoded settings
    is_admin_user = (
        telegram_id == int(settings.ROOT_OWNER_TELEGRAM_ID)
        or telegram_id in settings.SUPER_ADMIN_IDS
    )
    if not is_admin_user:
        res_admin = await db.execute(
            select(AdminUser.id).where(
                AdminUser.telegram_id == telegram_id,
                AdminUser.is_active == True
            )
        )
        is_admin_user = res_admin.scalar_one_or_none() is not None

    expected_role = "admin" if is_admin_user else "user"
    ref_id = referral_service.parse_referral_param(raw_start_param)

    # Fetch or create user
    result = await db.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()

    if not user:
        user = User(
            telegram_id=telegram_id,
            username=username,
            language="uz",
            role=expected_role,
            coins=0
        )
        db.add(user)
        await db.commit()
        await db.refresh(user)
        if ref_id:
            await referral_service.attach_pending_referral(
                db, user, ref_id, is_brand_new_user=True
            )
    else:
        user_changed = False
        if is_admin_user and user.role != "admin":
            user.role = "admin"
            user_changed = True
        if username and user.username != username:
            user.username = username
            user_changed = True
        if user_changed:
            await db.commit()

    if user.is_banned:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akkauntingiz qoidabuzarlik sababli bloklangan"
        )

    # Enforce mandatory channel subscription for Mini App access
    from app.services.mandatory_subscription_service import mandatory_sub_service
    if mandatory_sub_service.is_enabled:
        is_super = (
            mandatory_sub_service.is_super_admin_sync(telegram_id)
            or await mandatory_sub_service.is_super_admin(telegram_id)
        )
        if not is_super:
            from app.bot.bot import bot
            if bot:
                is_sub, channels, status_code, seconds_left = await mandatory_sub_service.check_user_subscription(
                    bot, telegram_id, force_fresh=auth_data.force_fresh
                )
                if not is_sub:
                    mandatory_sub_service.invalidate_user_cache(telegram_id)
                    try:
                        from aiogram.types import MenuButtonCommands
                        asyncio.create_task(
                            bot.set_chat_menu_button(chat_id=telegram_id, menu_button=MenuButtonCommands())
                        )
                    except Exception:
                        pass
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail={
                            "error": "MANDATORY_SUBSCRIPTION_REQUIRED",
                            "message": "Bot va Mini Appdan foydalanish uchun barcha majburiy kanallarga a'zo bo'lishingiz shart!",
                            "channels": channels
                        }
                    )
            # If subscribed, ensure native Telegram Menu Button is restored (non-blocking)
            try:
                from aiogram.types import MenuButtonWebApp, WebAppInfo
                from app.services.bot_menu_service import bot_menu_service
                play_url = bot_menu_service.get_play_url()
                asyncio.create_task(
                    bot.set_chat_menu_button(
                        chat_id=telegram_id,
                        menu_button=MenuButtonWebApp(text="🎮 FX ARENA", web_app=WebAppInfo(url=play_url))
                    )
                )
            except Exception:
                pass

    if user.referred_by_id and not user.referral_rewarded:
        await referral_service.qualify_and_reward_referral(db, user)

    # Issue signed Player JWT
    token_payload = {
        "sub": str(user.id),
        "telegram_id": user.telegram_id,
        "username": user.username,
        "role": user.role or "user",
        "token_scope": "player",
    }
    access_token = create_access_token(data=token_payload)

    user_resp = UserResponse.model_validate(user)
    return AuthResponse(
        access_token=access_token,
        token_type="bearer",
        user=user_resp,
        **user_resp.model_dump()
    )


@router.post("/onboarding", response_model=UserResponse)
async def submit_onboarding(
    payload: UserOnboardingRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Save 5 onboarding question responses submitted from Telegram Mini App (TMA).
    Protected against impersonating other players.
    """
    if payload.telegram_id and payload.telegram_id != current_user.telegram_id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Faqat o'z profilingiz uchun onboarding topshirishingiz mumkin"
        )

    user = current_user
    user.pubg_id = payload.pubg_id
    user.in_game_name = payload.in_game_name
    user.server = payload.server
    user.device = payload.device
    user.play_style = payload.play_style

    await db.commit()
    return user


@router.get("/me", response_model=UserResponse)
@router.get("/me/{telegram_id}", response_model=UserResponse)
async def get_user_profile(
    telegram_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get current user details (or target user if requested by self/admin)."""
    if telegram_id is None or telegram_id == current_user.telegram_id:
        return current_user

    result = await db.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    return user


@router.patch("/me", response_model=UserResponse)
@router.patch("/me/{telegram_id}", response_model=UserResponse)
async def update_user_profile(
    payload: UserUpdateRequest,
    telegram_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Update current user profile (In-game name, PUBG ID, server, device, play style, language).
    Strictly forbids modifying ELO ratings, stats, coins or other player accounts.
    """
    target_user = current_user
    if telegram_id is not None and telegram_id != current_user.telegram_id:
        if current_user.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Boshqa foydalanuvchi profilini o'zgartirish taqiqlangan"
            )
        result = await db.execute(select(User).where(User.telegram_id == telegram_id))
        target_user = result.scalar_one_or_none()
        if not target_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )

    if payload.phone_number is not None:
        target_user.phone_number = payload.phone_number
    if payload.pubg_id is not None:
        target_user.pubg_id = payload.pubg_id
    if payload.in_game_name is not None:
        target_user.in_game_name = payload.in_game_name
    if payload.first_name is not None:
        target_user.first_name = payload.first_name
    if payload.bio is not None:
        target_user.bio = payload.bio
    if payload.avatar_url is not None:
        target_user.avatar_url = payload.avatar_url
    if payload.server is not None:
        target_user.server = payload.server
    if payload.device is not None:
        target_user.device = payload.device
    if payload.play_style is not None:
        target_user.play_style = payload.play_style
    if payload.language is not None:
        target_user.language = payload.language

    await db.commit()
    return target_user


_leaderboard_cache = None
_leaderboard_cache_ts = 0.0
_ghost_setting_cached: Optional[bool] = None
_ghost_setting_ts = 0.0


def invalidate_leaderboard_cache():
    """Clear leaderboard cache so changes in admin/secret room reflect immediately."""
    global _leaderboard_cache, _leaderboard_cache_ts, _ghost_setting_cached, _ghost_setting_ts
    _leaderboard_cache = None
    _leaderboard_cache_ts = 0.0
    _ghost_setting_cached = None
    _ghost_setting_ts = 0.0


@router.get("/leaderboard", response_model=List[LeaderboardUserResponse])
async def get_leaderboard(
    limit: int = Query(100, ge=1, le=500),
    type: str = Query("coins", description="'coins' for Coin Tycoons or 'elo' for 1v1 Arena ELO"),
    fps: Optional[str] = Query(None, description="Optional FPS filter"),
    weapon: Optional[str] = Query(None, description="Optional weapon filter ('all', 'm416', 'm24')"),
    db: AsyncSession = Depends(get_db)
):
    """Get top active players sorted by coins balance (Coin Tycoons) or 1v1 ELO rating."""
    global _leaderboard_cache, _leaderboard_cache_ts, _ghost_setting_cached, _ghost_setting_ts
    now_ts = time.time()
    cache_key = f"{type}:{weapon}:{limit}"
    if type == "coins" and weapon is None and _leaderboard_cache is not None and (now_ts - _leaderboard_cache_ts < 3.0) and limit == 100:
        return _leaderboard_cache

    if not isinstance(limit, int):
        limit = 100

    # Fast cached check if ghost (bot) players should be shown (30-second memory cache)
    if _ghost_setting_cached is not None and (now_ts - _ghost_setting_ts < 30.0):
        show_ghosts = _ghost_setting_cached
    else:
        from app.models.system_setting import SystemSetting
        import json
        stmt_setting = select(SystemSetting.value_json).where(SystemSetting.key == "show_ghost_players_in_leaderboard")
        res_setting = await db.execute(stmt_setting)
        val = res_setting.scalar_one_or_none()
        show_ghosts = False
        if val is not None:
            try:
                parsed = json.loads(val) if isinstance(val, str) else val
                show_ghosts = bool(parsed.get("show_in_leaderboard", False)) if isinstance(parsed, dict) else bool(parsed)
            except Exception:
                show_ghosts = False
        _ghost_setting_cached = show_ghosts
        _ghost_setting_ts = now_ts

    query = select(User).where(User.is_banned == False)
    if not show_ghosts:
        query = query.where(User.is_bot == False)

    clean_wpn = (weapon or "").strip().lower()
    if type == "elo":
        if clean_wpn == "m24":
            query = query.order_by(User.m24_elo.desc(), User.id.asc())
        elif clean_wpn == "m416":
            query = query.order_by(User.m416_elo.desc(), User.id.asc())
        else:
            query = query.order_by(User.elo_rating.desc(), User.id.asc())
    else:
        query = query.order_by(User.coins.desc(), User.id.asc())

    query = query.limit(limit)
    result = await db.execute(query)
    users = result.scalars().all()

    leaderboard = []
    for idx, u in enumerate(users):
        if clean_wpn == "m24":
            player_elo = float(getattr(u, "m24_elo", None) or 1000.0)
        elif clean_wpn == "m416":
            player_elo = float(getattr(u, "m416_elo", None) or 1000.0)
        else:
            player_elo = float(getattr(u, "elo_rating", None) or 1000.0)

        leaderboard.append(
            LeaderboardUserResponse(
                rank=idx + 1,
                id=u.id,
                telegram_id=u.telegram_id,
                username=u.username,
                first_name=u.first_name,
                in_game_name=u.in_game_name,
                avatar_url=u.avatar_url,
                coins=u.coins or 0,
                server=u.server or "Yevropa",
                device=u.device or "Telefon",
                elo_rating=player_elo,
                is_bot=bool(getattr(u, "is_bot", False))
            )
        )

    if type == "coins" and weapon is None and limit == 100:
        _leaderboard_cache = leaderboard
        _leaderboard_cache_ts = now_ts
    return leaderboard


DEFAULT_ONBOARDING_QUESTIONS = [
    {
        "step": 1,
        "title": "PUBG Mobile ID raqamingizni kiriting:",
        "title_uz": "PUBG Mobile ID raqamingizni kiriting:",
        "field_name": "pubg_id",
        "description": "10 xonali raqamli UID (namuna: 5192840192)",
        "options": []
    },
    {
        "step": 2,
        "title": "O'yindagi nikneymingiz (In-game name):",
        "title_uz": "O'yindagi nikneymingiz (In-game name):",
        "field_name": "in_game_name",
        "description": "O'yindagi rasmiy nikneymingiz (kamida 2 ta belgi)",
        "options": []
    },
    {
        "step": 3,
        "title": "Qaysi serverda o'ynaysiz?",
        "title_uz": "Qaysi serverda o'ynaysiz?",
        "field_name": "server",
        "description": "Eng past ping beruvchi asosiy mintaqa",
        "options": [
            {"label": "🇪🇺 YEVROPA (Europe)", "value": "Yevropa"},
            {"label": "🇦🇪 YAQIN SHARQ (Middle East)", "value": "Yaqin Sharq"},
            {"label": "🇸🇬 OSIYO (Asia)", "value": "Osiyo"}
        ]
    },
    {
        "step": 4,
        "title": "Asosiy qurilmangiz / FPS imkoniyati?",
        "title_uz": "Asosiy qurilmangiz / FPS imkoniyati?",
        "field_name": "device",
        "description": "Qurilmaning ekrandagi kadrlar yangilanish chastotasi",
        "options": [
            {"label": "⚡ 45 FPS (Kam quvvatli / Barqaror)", "value": "45 FPS"},
            {"label": "🎮 60 FPS (Standart / Smooth)", "value": "60 FPS"},
            {"label": "🔥 90 FPS (Ultra Smooth / Esports)", "value": "90 FPS"},
            {"label": "🚀 120 FPS (Extreme / Flagship)", "value": "120 FPS"}
        ]
    },
    {
        "step": 5,
        "title": "Jangovar uslubingiz va asosiy rolingiz?",
        "title_uz": "Jangovar uslubingiz va asosiy rolingiz?",
        "field_name": "play_style",
        "description": "TDM 1v1 va turnirlardagi asosiy o'yin taktikangiz",
        "options": [
            {"label": "⚡ ASSAULTER (Shturm)", "value": "Assaulter"},
            {"label": "🎯 SNIPER (Snayper)", "value": "Sniper"},
            {"label": "🛡️ SUPPORT (Taktik)", "value": "Support"}
        ]
    }
]


@router.get("/onboarding-questions")
async def get_public_onboarding_questions(db: AsyncSession = Depends(get_db)):
    """Public onboarding questions endpoint for TMA Player App."""
    import json
    from app.models.system_setting import SystemSetting
    
    stmt = select(SystemSetting).where(SystemSetting.key == "onboarding_questions")
    res = await db.execute(stmt)
    setting = res.scalar_one_or_none()
    if not setting or not setting.value_json:
        return {"status": "success", "questions": DEFAULT_ONBOARDING_QUESTIONS}
    try:
        raw_questions = json.loads(setting.value_json)
        if not raw_questions:
            return {"status": "success", "questions": DEFAULT_ONBOARDING_QUESTIONS}
        normalized = []
        for idx, q in enumerate(raw_questions):
            title = q.get("title") or q.get("title_uz") or f"Savol #{idx + 1}"
            normalized.append({
                "step": int(q.get("step") or (idx + 1)),
                "title": title,
                "title_uz": title,
                "field_name": q.get("field_name") or f"field_{idx + 1}",
                "description": q.get("description") or "",
                "options": q.get("options") or []
            })
        return {"status": "success", "questions": normalized}
    except Exception:
        return {"status": "success", "questions": DEFAULT_ONBOARDING_QUESTIONS}


@router.get("/referrals/my", response_model=UserReferralOverviewResponse)
async def get_my_referrals(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Get authenticated player's referral links, rank, milestones, and invited squad list."""
    return await referral_service.get_user_referral_overview(db, current_user)


@router.post("/referrals/claim/{milestone_target}", response_model=MilestoneClaimResponse)
async def claim_my_referral_milestone(
    milestone_target: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Claim unlocked referral milestone chest reward."""
    try:
        return await referral_service.claim_milestone(db, current_user, milestone_target)
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
