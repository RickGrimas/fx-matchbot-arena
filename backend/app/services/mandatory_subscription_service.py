import asyncio
import json
import logging
import re
import time
from typing import List, Dict, Any, Optional, Tuple

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest, TelegramForbiddenError
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from sqlalchemy import select

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.models.system_setting import SystemSetting
from app.models.admin_user import AdminUser
from app.models.user import User

logger = logging.getLogger("fxtdm.subscription")

DEFAULT_MANDATORY_SUB: Dict[str, Any] = {
    "is_enabled": False,
    "instruction_text_uz": "⚠️ **Botdan to'liq foydalanish uchun quyidagi rasmiy havolalarga a'zo bo'ling!**\n\nBarcha havolalarga a'zo bo'lgach, pastdagi **«✅ A'zolikni tekshirish»** tugmasini bosing.",
    "instruction_text_ru": "⚠️ **Для использования всех функций бота необходимо подписаться на все каналы!**\n\nПосле подписки нажмите кнопку **«✅ Проверить подписку»** ниже.",
    "instruction_text_en": "⚠️ **To access all bot features, please subscribe to all channels!**\n\nAfter joining all channels, click the **«✅ Verify Subscription»** button below.",
    "not_joined_alert_uz": "❌ Siz hali barcha ko'rsatilgan havolalarga a'zo bo'lmadingiz!\nIltimos, havolalarga a'zo bo'ling va qaytadan tekshiring.",
    "not_joined_alert_ru": "❌ Вы еще не подписались на все указанные каналы!\nПожалуйста, подпишитесь на них и повторите попытку.",
    "not_joined_alert_en": "❌ You haven't subscribed to all required channels yet!\nPlease join them and try again.",
    "waiting_timer_seconds": 10,
    "waiting_alert_uz": "⏳ Obunalar tekshirilmoqda...\nIltimos, barcha havolalarga obuna bo'lganingizga ishonch hosil qiling va yana {seconds} soniyadan so'ng qayta bosing.",
    "waiting_alert_ru": "⏳ Проверка подписок...\nПожалуйста, убедитесь, что вы подписались на каналы, и повторите через {seconds} сек.",
    "waiting_alert_en": "⏳ Verifying subscriptions...\nPlease make sure you joined all channels and try again in {seconds} seconds.",
    "channels": []
}


def extract_clean_chat_id(identifier: Optional[str]) -> str:
    """
    Extracts a clean Telegram chat identifier (@channel or -100xxxxxxx) from
    various URL or text formats:
      - 'https://t.me/fx_arena' -> '@fx_arena'
      - 'https://t.me/fx_arena/' -> '@fx_arena'
      - 't.me/fx_arena' -> '@fx_arena'
      - '@fx_arena' -> '@fx_arena'
      - 'fx_arena' -> '@fx_arena'
      - '-100123456789' -> '-100123456789'
    """
    if not identifier:
        return ""
    val = str(identifier).strip()

    # Numeric ID (-100... or positive id)
    if val.startswith("-") or val.isdigit():
        return val

    # Strip URL queries & hashes
    val = val.split("?")[0].split("#")[0].strip().rstrip("/")

    # Regex for t.me link
    match = re.search(r"(?:https?://)?(?:www\.)?(?:t|telegram)\.me/([^/]+)", val, flags=re.IGNORECASE)
    if match:
        channel_name = match.group(1).lstrip("@").strip()
        if not channel_name.startswith("+") and channel_name.lower() != "joinchat":
            return f"@{channel_name}"
        return channel_name

    clean = val.lstrip("@").strip()
    return f"@{clean}" if clean else ""


class MandatorySubscriptionService:
    def __init__(self):
        self._config: Dict[str, Any] = dict(DEFAULT_MANDATORY_SUB)
        self._is_initialized: bool = False
        self._super_admin_ids: set[int] = {
            843508714,
            123456789,
            int(settings.ROOT_OWNER_TELEGRAM_ID),
            *(int(sid) for sid in settings.SUPER_ADMIN_IDS)
        }
        self._admin_ids: set[int] = set(self._super_admin_ids)
        # In-memory negative cache for regular users to avoid DB queries: { telegram_id: expire_timestamp }
        self._non_super_admin_cache: Dict[int, float] = {}
        # In-memory cache for positive subscription checks: { telegram_id: expire_timestamp }
        self._verified_cache: Dict[int, float] = {}
        self._cache_ttl: float = 60.0  # 60s TTL for continuous enforcement (user leaving channel is caught within 60s)
        # In-memory timer for external link verification: { telegram_id: expire_timestamp }
        self._verification_pending: Dict[int, float] = {}
        # In-memory cache for channel usernames to fast numeric chat IDs: { '@username': -100xxxx }
        self._numeric_id_cache: Dict[str, int] = {}

    async def init_settings(self) -> None:
        """Load mandatory subscription config from DB on startup, fallback to clean defaults."""
        try:
            async with AsyncSessionLocal() as session:
                stmt = select(SystemSetting).where(SystemSetting.key == "mandatory_subscription")
                res = await session.execute(stmt)
                st = res.scalar_one_or_none()
                if st and st.value_json:
                    parsed = json.loads(st.value_json)
                    if isinstance(parsed, dict):
                        self._config = {
                            "is_enabled": bool(parsed.get("is_enabled", False)),
                            "instruction_text_uz": parsed.get("instruction_text_uz") or DEFAULT_MANDATORY_SUB["instruction_text_uz"],
                            "instruction_text_ru": parsed.get("instruction_text_ru") or DEFAULT_MANDATORY_SUB["instruction_text_ru"],
                            "instruction_text_en": parsed.get("instruction_text_en") or DEFAULT_MANDATORY_SUB["instruction_text_en"],
                            "not_joined_alert_uz": parsed.get("not_joined_alert_uz") or DEFAULT_MANDATORY_SUB["not_joined_alert_uz"],
                            "not_joined_alert_ru": parsed.get("not_joined_alert_ru") or DEFAULT_MANDATORY_SUB["not_joined_alert_ru"],
                            "not_joined_alert_en": parsed.get("not_joined_alert_en") or DEFAULT_MANDATORY_SUB["not_joined_alert_en"],
                            "waiting_timer_seconds": int(parsed.get("waiting_timer_seconds") or DEFAULT_MANDATORY_SUB["waiting_timer_seconds"]),
                            "waiting_alert_uz": parsed.get("waiting_alert_uz") or DEFAULT_MANDATORY_SUB["waiting_alert_uz"],
                            "waiting_alert_ru": parsed.get("waiting_alert_ru") or DEFAULT_MANDATORY_SUB["waiting_alert_ru"],
                            "waiting_alert_en": parsed.get("waiting_alert_en") or DEFAULT_MANDATORY_SUB["waiting_alert_en"],
                            "channels": list(parsed.get("channels", []))
                        }
                        self._is_initialized = True
                        logger.info(
                            f"Loaded mandatory subscription config from DB: "
                            f"enabled={self._config['is_enabled']}, {len(self._config['channels'])} channel(s)."
                        )
        except Exception as e:
            logger.warning(f"Could not load mandatory_subscription from DB: {e}. Using defaults.")

        if not self._is_initialized:
            self._config = dict(DEFAULT_MANDATORY_SUB)
            self._is_initialized = True

        await self.refresh_exempt_admins()

    async def refresh_exempt_admins(self) -> None:
        """Fetch all recognized super admin IDs (full bypass) and general sub-admin IDs."""
        super_admins: set[int] = {
            843508714,
            123456789,
            int(settings.ROOT_OWNER_TELEGRAM_ID),
            *(int(sid) for sid in settings.SUPER_ADMIN_IDS)
        }
        all_admins: set[int] = set(super_admins)
        try:
            async with AsyncSessionLocal() as session:
                # 1. Fetch only full Super Admins
                stmt_super = select(AdminUser.telegram_id).where(
                    AdminUser.role == "super_admin",
                    AdminUser.is_active == True
                )
                res_super = await session.execute(stmt_super)
                for tid in res_super.scalars().all():
                    if tid:
                        super_admins.add(int(tid))
                        all_admins.add(int(tid))

                # 2. Fetch all other active sub-admins
                stmt_admin = select(AdminUser.telegram_id).where(AdminUser.is_active == True)
                res_admin = await session.execute(stmt_admin)
                for tid in res_admin.scalars().all():
                    if tid:
                        all_admins.add(int(tid))

                stmt_u = select(User.telegram_id).where(User.role == "admin", User.is_banned == False)
                res_u = await session.execute(stmt_u)
                for tid in res_u.scalars().all():
                    if tid:
                        all_admins.add(int(tid))

            self._super_admin_ids = super_admins
            self._admin_ids = all_admins
        except Exception as e:
            logger.warning(f"Could not refresh exempt admins: {e}")

    def register_admin(self, telegram_id: Optional[int]) -> None:
        """Dynamically add admin ID to bypass list without restart."""
        if telegram_id:
            try:
                self._admin_ids.add(int(telegram_id))
            except Exception:
                pass

    def unregister_admin(self, telegram_id: Optional[int]) -> None:
        """Remove admin ID from bypass list."""
        if telegram_id:
            try:
                self._admin_ids.discard(int(telegram_id))
            except Exception:
                pass

    def invalidate_user_cache(self, telegram_id: Optional[int]) -> None:
        """Invalidate verified subscription cache for user (e.g. when leaving channel)."""
        if telegram_id:
            try:
                tid = int(telegram_id)
                self._verified_cache.pop(tid, None)
            except Exception:
                pass

    @property
    def is_enabled(self) -> bool:
        return bool(self._config.get("is_enabled", False))

    def get_config(self) -> Dict[str, Any]:
        """Return full configuration dict."""
        return {
            "is_enabled": self._config.get("is_enabled", False),
            "instruction_text_uz": self._config.get("instruction_text_uz", DEFAULT_MANDATORY_SUB["instruction_text_uz"]),
            "instruction_text_ru": self._config.get("instruction_text_ru", DEFAULT_MANDATORY_SUB["instruction_text_ru"]),
            "instruction_text_en": self._config.get("instruction_text_en", DEFAULT_MANDATORY_SUB["instruction_text_en"]),
            "not_joined_alert_uz": self._config.get("not_joined_alert_uz", DEFAULT_MANDATORY_SUB["not_joined_alert_uz"]),
            "not_joined_alert_ru": self._config.get("not_joined_alert_ru", DEFAULT_MANDATORY_SUB["not_joined_alert_ru"]),
            "not_joined_alert_en": self._config.get("not_joined_alert_en", DEFAULT_MANDATORY_SUB["not_joined_alert_en"]),
            "waiting_timer_seconds": int(self._config.get("waiting_timer_seconds", DEFAULT_MANDATORY_SUB["waiting_timer_seconds"])),
            "waiting_alert_uz": self._config.get("waiting_alert_uz", DEFAULT_MANDATORY_SUB["waiting_alert_uz"]),
            "waiting_alert_ru": self._config.get("waiting_alert_ru", DEFAULT_MANDATORY_SUB["waiting_alert_ru"]),
            "waiting_alert_en": self._config.get("waiting_alert_en", DEFAULT_MANDATORY_SUB["waiting_alert_en"]),
            "channels": list(self._config.get("channels", []))
        }

    def get_active_channels(self) -> List[Dict[str, Any]]:
        """Return only active channels configured for mandatory subscription."""
        if not self.is_enabled:
            return []
        channels = self._config.get("channels", [])
        return [ch for ch in channels if ch.get("is_active", True)]

    def set_config(self, new_config: Dict[str, Any]) -> None:
        """Update in-memory configuration cache."""
        sanitized_channels = []
        for ch in new_config.get("channels", []):
            item = dict(ch)
            title = str(item.get("title", "")).strip() or "📢 Havola"
            url = str(item.get("url", "")).strip()
            ch_type = str(item.get("channel_type", "")).strip().lower()
            if ch_type not in ("telegram", "external"):
                ch_type = "telegram" if ("t.me" in url or "@" in url) else "external"

            chat_id = str(item.get("chat_id", "")).strip()
            if ch_type == "telegram" and not chat_id and url:
                chat_id = extract_clean_chat_id(url)

            # Auto-format URL
            if url and not url.startswith("http"):
                if url.startswith("@"):
                    url = f"https://t.me/{url[1:]}"
                else:
                    url = f"https://{url}"

            sanitized_channels.append({
                "id": str(item.get("id") or f"chan_{int(time.time()*1000)}"),
                "title": title,
                "url": url,
                "channel_type": ch_type,
                "chat_id": chat_id if ch_type == "telegram" else "",
                "is_active": bool(item.get("is_active", True))
            })

        self._config = {
            "is_enabled": bool(new_config.get("is_enabled", False)),
            "instruction_text_uz": (new_config.get("instruction_text_uz") or DEFAULT_MANDATORY_SUB["instruction_text_uz"]).strip(),
            "instruction_text_ru": (new_config.get("instruction_text_ru") or DEFAULT_MANDATORY_SUB["instruction_text_ru"]).strip(),
            "instruction_text_en": (new_config.get("instruction_text_en") or DEFAULT_MANDATORY_SUB["instruction_text_en"]).strip(),
            "not_joined_alert_uz": (new_config.get("not_joined_alert_uz") or DEFAULT_MANDATORY_SUB["not_joined_alert_uz"]).strip(),
            "not_joined_alert_ru": (new_config.get("not_joined_alert_ru") or DEFAULT_MANDATORY_SUB["not_joined_alert_ru"]).strip(),
            "not_joined_alert_en": (new_config.get("not_joined_alert_en") or DEFAULT_MANDATORY_SUB["not_joined_alert_en"]).strip(),
            "waiting_timer_seconds": max(3, int(new_config.get("waiting_timer_seconds") or 10)),
            "waiting_alert_uz": (new_config.get("waiting_alert_uz") or DEFAULT_MANDATORY_SUB["waiting_alert_uz"]).strip(),
            "waiting_alert_ru": (new_config.get("waiting_alert_ru") or DEFAULT_MANDATORY_SUB["waiting_alert_ru"]).strip(),
            "waiting_alert_en": (new_config.get("waiting_alert_en") or DEFAULT_MANDATORY_SUB["waiting_alert_en"]).strip(),
            "channels": sanitized_channels
        }
        # Invalidate verification cache on settings change
        self._verified_cache.clear()
        self._verification_pending.clear()

    def is_super_admin_sync(self, telegram_id: Optional[int]) -> bool:
        """Return True if telegram_id is a verified Super Admin (fast in-memory check)."""
        if not telegram_id:
            return False
        try:
            tid = int(telegram_id)
            if tid in (843508714, 123456789) or tid == int(settings.ROOT_OWNER_TELEGRAM_ID) or tid in settings.SUPER_ADMIN_IDS:
                return True
            return tid in self._super_admin_ids
        except Exception:
            return False

    async def is_super_admin(self, telegram_id: Optional[int]) -> bool:
        """Return True if telegram_id is a verified Super Admin (DB lookup with negative cache)."""
        if self.is_super_admin_sync(telegram_id):
            return True
        if not telegram_id:
            return False
        try:
            tid = int(telegram_id)
            now = time.time()
            if tid in self._non_super_admin_cache and now < self._non_super_admin_cache[tid]:
                return False

            async with AsyncSessionLocal() as session:
                stmt = select(AdminUser.id).where(
                    AdminUser.telegram_id == tid,
                    AdminUser.role == "super_admin",
                    AdminUser.is_active == True
                )
                res = await session.execute(stmt)
                if res.scalar_one_or_none() is not None:
                    self._super_admin_ids.add(tid)
                    self._non_super_admin_cache.pop(tid, None)
                    return True

            self._non_super_admin_cache[tid] = now + 300.0
        except Exception:
            pass
        return False

    def is_exempt(self, telegram_id: Optional[int]) -> bool:
        """Return True only if telegram_id is a full Super Admin."""
        return self.is_super_admin_sync(telegram_id)

    def get_instruction_text(self, lang: str = "uz") -> str:
        """Get localized instruction message."""
        lang_key = f"instruction_text_{lang}"
        return self._config.get(lang_key) or self._config.get("instruction_text_uz") or DEFAULT_MANDATORY_SUB["instruction_text_uz"]

    def get_not_joined_alert(self, lang: str = "uz") -> str:
        """Get localized not joined alert message."""
        lang_key = f"not_joined_alert_{lang}"
        return self._config.get(lang_key) or self._config.get("not_joined_alert_uz") or DEFAULT_MANDATORY_SUB["not_joined_alert_uz"]

    def get_waiting_alert(self, lang: str = "uz", seconds: int = 10) -> str:
        """Get localized waiting alert message with countdown seconds."""
        lang_key = f"waiting_alert_{lang}"
        tpl = self._config.get(lang_key) or self._config.get("waiting_alert_uz") or DEFAULT_MANDATORY_SUB["waiting_alert_uz"]
        return tpl.replace("{seconds}", str(seconds))

    async def check_user_subscription(
        self,
        bot: Bot,
        telegram_id: int,
        force_fresh: bool = False
    ) -> Tuple[bool, List[Dict[str, Any]], str, int]:
        """
        Check if user is a member of all active channels and external links.
        Returns (all_subscribed: bool, channel_statuses: list, status_code: str, seconds_left: int).
        status_code: 'ok', 'telegram_not_joined', 'waiting_timer', 'prompt'
        """
        active_channels = self.get_active_channels()
        if not self.is_enabled or not active_channels:
            return True, [], "ok", 0

        now = time.time()
        if not force_fresh and telegram_id in self._verified_cache:
            if now < self._verified_cache[telegram_id]:
                return True, [], "ok", 0

        channel_statuses = []
        all_telegram_joined = True
        has_external_links = any(ch.get("channel_type") == "external" for ch in active_channels)

        for ch in active_channels:
            ch_type = ch.get("channel_type", "telegram")
            if ch_type == "external":
                # External link (Instagram, TikTok, YouTube, etc.)
                channel_statuses.append({
                    **ch,
                    "is_member": None,
                    "status_note": "Tashqi havola"
                })
                continue

            # Telegram channel verification
            chat_id = ch.get("chat_id")
            if not chat_id and ch.get("url"):
                chat_id = extract_clean_chat_id(ch.get("url"))

            if not chat_id:
                channel_statuses.append({
                    **ch,
                    "is_member": True,
                    "status_note": "No chat_id to verify"
                })
                continue

            clean_target = extract_clean_chat_id(chat_id)
            is_member = False
            status_note = ""

            try:
                if clean_target.startswith("-") or clean_target.isdigit():
                    target_chat_param = int(clean_target)
                elif clean_target in self._numeric_id_cache:
                    target_chat_param = self._numeric_id_cache[clean_target]
                else:
                    target_chat_param = clean_target

                member = await bot.get_chat_member(chat_id=target_chat_param, user_id=telegram_id)
                status_str = member.status

                if status_str in ("creator", "administrator", "member"):
                    is_member = True
                elif status_str == "restricted":
                    is_member = getattr(member, "is_member", False)
                else:
                    is_member = False
                    all_telegram_joined = False

                # Opportunistically cache resolved numeric ID for usernames
                if isinstance(target_chat_param, str):
                    try:
                        c_info = await bot.get_chat(chat_id=target_chat_param)
                        if c_info and c_info.id:
                            self._numeric_id_cache[clean_target] = int(c_info.id)
                    except Exception:
                        pass

            except TelegramBadRequest as ex:
                err_text = str(ex).lower()
                logger.warning(f"getChatMember TelegramBadRequest for user {telegram_id} on {clean_target}: {ex}")
                if "user not found" in err_text or "member list is inaccessible" in err_text:
                    is_member = False
                    all_telegram_joined = False
                elif "chat not found" in err_text:
                    status_note = "Kanal topilmadi (Bot qo'shilmagan)"
                    is_member = False
                    all_telegram_joined = False
                else:
                    is_member = False
                    all_telegram_joined = False

            except TelegramForbiddenError as ex:
                logger.warning(f"getChatMember TelegramForbiddenError for bot on {clean_target}: {ex}")
                status_note = "Bot kanaldan chetlashtirilgan"
                is_member = False
                all_telegram_joined = False

            except Exception as ex:
                logger.error(f"Unexpected getChatMember error for user {telegram_id} on {clean_target}: {ex}")
                is_member = False
                all_telegram_joined = False

            channel_statuses.append({
                **ch,
                "is_member": is_member,
                "status_note": status_note
            })

        # Step 1: If user failed telegram channels, reject immediately
        if not all_telegram_joined:
            self._verified_cache.pop(telegram_id, None)
            return False, channel_statuses, "telegram_not_joined", 0

        # Step 2: Handle external links (Smart Timer Verification)
        if has_external_links:
            if not force_fresh:
                # Regular message check: if not already confirmed in cache, prompt
                if telegram_id not in self._verified_cache or now >= self._verified_cache[telegram_id]:
                    return False, channel_statuses, "prompt", 0
                return True, channel_statuses, "ok", 0

            # User clicked 'Verify' button (force_fresh=True)
            timer_duration = int(self._config.get("waiting_timer_seconds", 10))
            if telegram_id not in self._verification_pending:
                # First time clicking verify: start timer!
                self._verification_pending[telegram_id] = now + timer_duration
                return False, channel_statuses, "waiting_timer", timer_duration

            expires_at = self._verification_pending[telegram_id]
            if now < expires_at:
                # Still waiting
                seconds_left = max(1, int(expires_at - now))
                return False, channel_statuses, "waiting_timer", seconds_left
            else:
                # Timer expired! External verification fulfilled!
                self._verification_pending.pop(telegram_id, None)
                self._verified_cache[telegram_id] = now + self._cache_ttl
                return True, channel_statuses, "ok", 0

        # No external links and all telegram channels joined
        self._verified_cache[telegram_id] = now + self._cache_ttl
        return True, channel_statuses, "ok", 0

    def build_subscription_markup(
        self,
        lang: str = "uz",
        channel_statuses: Optional[List[Dict[str, Any]]] = None
    ) -> InlineKeyboardMarkup:
        """
        Builds sleek InlineKeyboardMarkup with:
          - Uniform, clean buttons (with URLs) - all looking identical without platform logos
          - Verification trigger button ('✅ A'zolikni tekshirish')
        """
        channels = channel_statuses if channel_statuses is not None else self.get_active_channels()

        keyboard_rows: List[List[InlineKeyboardButton]] = []

        for idx, ch in enumerate(channels, start=1):
            title = str(ch.get("title") or f"Havola #{idx}").strip()
            url = ch.get("url") or "https://t.me/"

            # All buttons look completely uniform: 👉 {title} or ✅ {title}
            if ch.get("is_member") is True:
                button_text = f"✅ {title}"
            else:
                button_text = f"👉 {title}"

            keyboard_rows.append([InlineKeyboardButton(text=button_text, url=url)])

        # Verification action button
        verify_labels = {
            "uz": "✅ A'zolikni tekshirish",
            "ru": "✅ Проверить подписку",
            "en": "✅ Verify Subscription"
        }
        btn_verify_text = verify_labels.get(lang, "✅ A'zolikni tekshirish")

        keyboard_rows.append([
            InlineKeyboardButton(text=btn_verify_text, callback_data="check_subscription")
        ])

        return InlineKeyboardMarkup(inline_keyboard=keyboard_rows)

    async def test_single_channel(self, bot: Bot, chat_identifier: str) -> Dict[str, Any]:
        """
        Admin helper to test if a channel exists and if the bot has admin rights.
        Returns diagnostic info.
        """
        clean_target = extract_clean_chat_id(chat_identifier)
        if not clean_target:
            return {
                "ok": False,
                "error": "Kanal identifikatori noto'g'ri (URL, @username yoki -100 ID kiriting)"
            }

        target_param = int(clean_target) if (clean_target.startswith("-") or clean_target.isdigit()) else clean_target

        try:
            chat = await bot.get_chat(chat_id=target_param)
            bot_user = await bot.get_me()
            bot_member = await bot.get_chat_member(chat_id=target_param, user_id=bot_user.id)

            is_admin = bot_member.status in ("administrator", "creator")
            member_count = None
            try:
                member_count = await bot.get_chat_member_count(chat_id=target_param)
            except Exception:
                pass

            return {
                "ok": True,
                "chat_id": str(chat.id),
                "title": chat.title,
                "username": chat.username,
                "type": chat.type,
                "is_bot_admin": is_admin,
                "bot_status": bot_member.status,
                "member_count": member_count,
                "message": (
                    f"✅ Kanal muvaffaqiyatli tekshirildi: '{chat.title}' "
                    f"({'Admin' if is_admin else '⚠️ Bot admin emas! Obunani tekshirish uchun admin huquqi kerak.'})"
                )
            }
        except TelegramBadRequest as ex:
            err = str(ex)
            if "chat not found" in err.lower():
                return {
                    "ok": False,
                    "error": "Kanal topilmadi! Bot ushbu kanalga qo'shilganini va kanal ochiqligini tekshiring."
                }
            return {"ok": False, "error": f"Telegram API xatosi: {err}"}
        except TelegramForbiddenError as ex:
            return {
                "ok": False,
                "error": "Bot ushbu kanalda taqiqlangan yoki yetarli huquqqa ega emas."
            }
        except Exception as ex:
            return {"ok": False, "error": f"Kutilmagan xatolik: {str(ex)}"}


# Global singleton instance
mandatory_sub_service = MandatorySubscriptionService()
