import time
from typing import Dict, Tuple
from sqlalchemy import select
from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.models.admin_user import AdminUser
from app.services.bot_menu_service import bot_menu_service
from app.services.mandatory_subscription_service import mandatory_sub_service
from app.core.config import settings

# In-memory caches to eliminate 1.5s - 3s per-button-click database latency
_USER_LANG_CACHE: Dict[int, Tuple[str, float]] = {}  # {telegram_id: (lang, expire_ts)}
_USER_PHONE_CACHE: Dict[int, Tuple[bool, float]] = {}  # {telegram_id: (is_registered, expire_ts)}


async def get_or_create_user(
    telegram_id: int,
    username: str | None = None,
    first_name: str | None = None,
    phone_number: str | None = None,
    referrer_tg_id: int | None = None,
    qualify_now: bool = False,
    bot=None,
) -> User:
    """Fetch existing user from DB or create a new user record, automatically syncing admin & referral status."""
    from app.services.referral_service import referral_service

    async with AsyncSessionLocal() as session:
        # Check if user is registered in AdminUser table or hardcoded settings
        is_admin_user = (
            telegram_id == int(settings.ROOT_OWNER_TELEGRAM_ID)
            or telegram_id in settings.SUPER_ADMIN_IDS
        )
        if not is_admin_user:
            res_admin = await session.execute(
                select(AdminUser.id).where(
                    AdminUser.telegram_id == telegram_id,
                    AdminUser.is_active == True
                )
            )
            is_admin_user = res_admin.scalar_one_or_none() is not None

        if is_admin_user:
            bot_menu_service.register_admin(telegram_id)
            mandatory_sub_service.register_admin(telegram_id)

        target_role = "admin" if is_admin_user else "user"

        result = await session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        user = result.scalar_one_or_none()

        if not user:
            user = User(
                telegram_id=telegram_id,
                username=username,
                first_name=first_name,
                phone_number=phone_number,
                language="uz",
                role=target_role,
                coins=0
            )
            session.add(user)
            await session.commit()
            await session.refresh(user)

            if referrer_tg_id:
                await referral_service.attach_pending_referral(
                    session,
                    user,
                    referrer_tg_id,
                    is_brand_new_user=True,
                )
        else:
            changed = False
            if is_admin_user and user.role != "admin":
                user.role = "admin"
                changed = True
            if username and user.username != username:
                user.username = username
                changed = True
            if first_name and not user.first_name:
                user.first_name = first_name
                changed = True
            if phone_number and user.phone_number != phone_number:
                user.phone_number = phone_number
                changed = True
            if changed:
                await session.commit()
                await session.refresh(user)

        if qualify_now and user.referred_by_id and not user.referral_rewarded:
            await referral_service.qualify_and_reward_referral(session, user, bot=bot)
            await session.refresh(user)

        # Update in-memory caches
        now = time.time()
        _USER_LANG_CACHE[telegram_id] = (user.language or "uz", now + 600.0)
        if user.phone_number and str(user.phone_number).strip():
            _USER_PHONE_CACHE[telegram_id] = (True, now + 86400.0)

        return user


async def get_user_language(telegram_id: int) -> str:
    """Get language setting for user with in-memory cache, default to Uzbek ('uz')."""
    now = time.time()
    cached = _USER_LANG_CACHE.get(telegram_id)
    if cached and now < cached[1]:
        return cached[0]

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(User.language).where(User.telegram_id == telegram_id)
        )
        lang = result.scalar_one_or_none()
        final_lang = lang if lang else "uz"
        _USER_LANG_CACHE[telegram_id] = (final_lang, now + 600.0)
        return final_lang


async def set_user_language(telegram_id: int, language: str) -> None:
    """Update user language in DB and update in-memory cache immediately."""
    _USER_LANG_CACHE[telegram_id] = (language, time.time() + 600.0)
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(User).where(User.telegram_id == telegram_id)
        )
        user = result.scalar_one_or_none()
        if user:
            user.language = language
        else:
            user = User(
                telegram_id=telegram_id,
                language=language
            )
            session.add(user)
        await session.commit()


async def is_user_phone_registered(telegram_id: int) -> bool:
    """Check whether user has a verified phone number registered with in-memory caching."""
    from app.services.mandatory_subscription_service import mandatory_sub_service
    if mandatory_sub_service.is_super_admin_sync(telegram_id):
        return True

    now = time.time()
    cached = _USER_PHONE_CACHE.get(telegram_id)
    if cached and now < cached[1]:
        return cached[0]

    if await mandatory_sub_service.is_super_admin(telegram_id):
        return True

    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(User.phone_number).where(User.telegram_id == telegram_id)
        )
        phone = result.scalar_one_or_none()
        is_reg = bool(phone and str(phone).strip())
        _USER_PHONE_CACHE[telegram_id] = (is_reg, now + (86400.0 if is_reg else 300.0))
        return is_reg
