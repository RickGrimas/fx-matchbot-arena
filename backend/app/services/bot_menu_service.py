import json
import logging
import re
import time
from typing import List, Dict, Any, Optional, Tuple, Set
from sqlalchemy import select
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, WebAppInfo

from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.models.system_setting import SystemSetting
from app.models.admin_user import AdminUser
from app.models.user import User

logger = logging.getLogger("fxtdm.bot_menu")


def normalize_text(text: Optional[str]) -> str:
    """Normalize text by stripping variation selectors, zero-width spaces, and extra whitespace."""
    if not text:
        return ""
    # Remove unicode variation selectors (\ufe00-\ufe0f) and zero-width spaces (\u200b-\u200d)
    cleaned = re.sub(r'[\ufe00-\ufe0f\u200b-\u200d]', '', str(text))
    return cleaned.strip().lower()


def clean_url(url: Optional[str]) -> str:
    """Sanitize and auto-fix typical URL typos (e.g. vercel.ap -> vercel.app)."""
    if not url:
        return settings.MINI_APP_URL or "https://fxtdm-frontend.onrender.com"
    
    clean = url.strip()
    # Fix .ap -> .app typo on vercel domain or any domain ending in .ap
    if re.search(r'\.ap$', clean, re.IGNORECASE):
        clean += "p"
    elif ".ap/" in clean.lower():
        clean = re.sub(r'\.ap/', '.app/', clean, flags=re.IGNORECASE)
    
    if not clean.startswith("http://") and not clean.startswith("https://"):
        clean = "https://" + clean
        
    return clean


DEFAULT_BOT_MENU: List[Dict[str, Any]] = [
    {
        "id": "btn_arena",
        "text_uz": "⚔️ TDM Arena (1v1 Match & ELO)",
        "text_ru": "⚔️ TDM Арена (1v1 Дуэли & ELO)",
        "text_en": "⚔️ TDM Arena (1v1 Matches & ELO)",
        "button_type": "action",
        "payload": "arena",
        "row": 0,
        "is_active": True
    },
    {
        "id": "btn_play",
        "text_uz": "🎮 FX Mini App (3D Tanga & Spin)",
        "text_ru": "🎮 FX Mini App (Монета & Спин)",
        "text_en": "🎮 FX Mini App (Coin & Spin)",
        "button_type": "webapp",
        "payload": clean_url(settings.MINI_APP_URL or "https://fxtdm-frontend.onrender.com"),
        "row": 0,
        "is_active": True
    },
    {
        "id": "btn_profile",
        "text_uz": "👤 Mening Profilim",
        "text_ru": "👤 Мой Профиль",
        "text_en": "👤 My Profile",
        "button_type": "action",
        "payload": "profile",
        "row": 1,
        "is_active": True
    },
    {
        "id": "btn_leaderboard",
        "text_uz": "🏆 Global Reyting",
        "text_ru": "🏆 Глобальный Рейтинг",
        "text_en": "🏆 Global Leaderboard",
        "button_type": "action",
        "payload": "leaderboard",
        "row": 1,
        "is_active": True
    },
    {
        "id": "btn_referrals",
        "text_uz": "👥 Do'stlarni Taklif Qilish",
        "text_ru": "👥 Пригласить Друзей",
        "text_en": "👥 Invite Friends",
        "button_type": "action",
        "payload": "referrals",
        "row": 2,
        "is_active": True
    },
    {
        "id": "btn_ai_assistant",
        "text_uz": "🤖 AI Yordamchi",
        "text_ru": "🤖 AI Помощник",
        "text_en": "🤖 AI Assistant",
        "button_type": "action",
        "payload": "ai_assistant",
        "row": 2,
        "is_active": True
    },
    {
        "id": "btn_feedback",
        "text_uz": "📨 Shikoyat & Takliflar",
        "text_ru": "📨 Жалобы & Предложения",
        "text_en": "📨 Feedback & Support",
        "button_type": "action",
        "payload": "feedback",
        "row": 3,
        "is_active": True
    },
    {
        "id": "btn_settings",
        "text_uz": "⚙️ Sozlamalar",
        "text_ru": "⚙️ Настройки",
        "text_en": "⚙️ Settings",
        "button_type": "action",
        "payload": "settings",
        "row": 4,
        "is_active": True
    },
    {
        "id": "btn_rules",
        "text_uz": "📖 Qoidalar va Qo'llanma",
        "text_ru": "📖 Правила и Инструкция",
        "text_en": "📖 Rules & Guide",
        "button_type": "action",
        "payload": "rules",
        "row": 4,
        "is_active": True
    }
]


class BotMenuService:
    def __init__(self):
        self._cache: List[Dict[str, Any]] = [dict(b) for b in DEFAULT_BOT_MENU]
        self._is_initialized: bool = False
        
        # Hardcoded and immutable default super admins
        self._admin_ids: Set[int] = {
            843508714,
            int(settings.ROOT_OWNER_TELEGRAM_ID),
            *(int(sid) for sid in settings.SUPER_ADMIN_IDS)
        }
        # In-memory negative cache for regular users to prevent intercontinental DB queries: { telegram_id: expire_ts }
        self._non_admin_cache: Dict[int, float] = {}
        self._admin_cache_ttl: float = 300.0  # 5 minutes cache TTL

    async def init_menu(self) -> None:
        """Load configured menu and admin telegram IDs from DB on startup, fallback to clean defaults."""
        try:
            async with AsyncSessionLocal() as session:
                stmt = select(SystemSetting).where(SystemSetting.key == "bot_menu")
                res = await session.execute(stmt)
                st = res.scalar_one_or_none()
                if st and st.value_json:
                    buttons = json.loads(st.value_json)
                    if isinstance(buttons, list) and len(buttons) > 0:
                        has_referrals = any(
                            b.get("id") == "btn_referrals" or b.get("payload") == "referrals"
                            for b in buttons
                        )
                        if not has_referrals:
                            ref_default = next(
                                (dict(b) for b in DEFAULT_BOT_MENU if b.get("id") == "btn_referrals"),
                                None
                            )
                            if ref_default:
                                max_row = max((int(b.get("row") or 0) for b in buttons), default=0)
                                ref_default["row"] = max_row + 1
                                buttons.append(ref_default)

                        has_feedback = any(
                            b.get("id") == "btn_feedback" or b.get("payload") == "feedback"
                            for b in buttons
                        )
                        if not has_feedback:
                            feed_default = next(
                                (dict(b) for b in DEFAULT_BOT_MENU if b.get("id") == "btn_feedback"),
                                None
                            )
                            if feed_default:
                                max_row = max((int(b.get("row") or 0) for b in buttons), default=0)
                                feed_default["row"] = max_row + 1
                                buttons.append(feed_default)

                        self.set_menu(buttons)
                        self._is_initialized = True
                        logger.info(f"Loaded {len(buttons)} dynamic Telegram bot menu buttons from DB.")
        except Exception as e:
            logger.warning(f"Could not load bot_menu from DB: {e}. Using clean defaults.")

        if not self._is_initialized:
            self._cache = [dict(b) for b in DEFAULT_BOT_MENU]
            self._is_initialized = True

        # Refresh recognized admin IDs
        await self.refresh_admin_ids()

    async def refresh_admin_ids(self) -> None:
        """Fetch all recognized admin Telegram IDs from DB and populate in-memory set."""
        admins: Set[int] = {
            int(settings.ROOT_OWNER_TELEGRAM_ID),
            *(int(sid) for sid in settings.SUPER_ADMIN_IDS)
        }
        try:
            async with AsyncSessionLocal() as session:
                # 1. Active admins from admin_users table
                stmt_admin = select(AdminUser.telegram_id).where(AdminUser.is_active == True)
                res_admin = await session.execute(stmt_admin)
                for tid in res_admin.scalars().all():
                    if tid:
                        admins.add(int(tid))

                # 2. Users with role='admin' in users table
                stmt_u = select(User.telegram_id).where(User.role == "admin", User.is_banned == False)
                res_u = await session.execute(stmt_u)
                for tid in res_u.scalars().all():
                    if tid:
                        admins.add(int(tid))
                        
            self._admin_ids = admins
            logger.info(f"Refreshed recognized admin Telegram IDs: {len(admins)} admin(s) registered.")
        except Exception as e:
            logger.warning(f"Could not refresh admin IDs from DB: {e}")

    def register_admin(self, telegram_id: Optional[int]) -> None:
        """Dynamically add admin ID to in-memory cache without needing bot restart."""
        if telegram_id:
            try:
                tid = int(telegram_id)
                self._admin_ids.add(tid)
                self._non_admin_cache.pop(tid, None)
            except Exception:
                pass

    def unregister_admin(self, telegram_id: Optional[int]) -> None:
        """Remove admin ID from cache if admin was deleted or deactivated."""
        if telegram_id:
            try:
                tid = int(telegram_id)
                self._admin_ids.discard(tid)
                self._non_admin_cache[tid] = time.time() + self._admin_cache_ttl
            except Exception:
                pass

    def is_admin_sync(self, telegram_id: Optional[int]) -> bool:
        """Synchronously check if a telegram_id is an authorized system admin."""
        if not telegram_id:
            return False
        try:
            tid = int(telegram_id)
            if tid == 843508714 or tid == int(settings.ROOT_OWNER_TELEGRAM_ID) or tid in settings.SUPER_ADMIN_IDS:
                return True
            return tid in self._admin_ids
        except Exception:
            return False

    async def is_admin(self, telegram_id: Optional[int]) -> bool:
        """Asynchronously verify admin rights with memory-first caching to prevent 2s DB lag."""
        if not telegram_id:
            return False
        try:
            tid = int(telegram_id)
            if tid == 843508714 or tid == int(settings.ROOT_OWNER_TELEGRAM_ID) or tid in settings.SUPER_ADMIN_IDS:
                return True
            if tid in self._admin_ids:
                return True

            # Fast negative cache check: if recently confirmed non-admin, return False instantly (0.001ms)
            now = time.time()
            if tid in self._non_admin_cache and now < self._non_admin_cache[tid]:
                return False
        except Exception:
            return False

        # Only query database if not in positive or negative cache
        try:
            async with AsyncSessionLocal() as session:
                stmt_admin = select(AdminUser.id).where(
                    AdminUser.telegram_id == tid,
                    AdminUser.is_active == True
                )
                res = await session.execute(stmt_admin)
                if res.scalar_one_or_none() is not None:
                    self._admin_ids.add(tid)
                    self._non_admin_cache.pop(tid, None)
                    return True

                stmt_user = select(User.id).where(
                    User.telegram_id == tid,
                    User.role == "admin",
                    User.is_banned == False
                )
                res_u = await session.execute(stmt_user)
                if res_u.scalar_one_or_none() is not None:
                    self._admin_ids.add(tid)
                    self._non_admin_cache.pop(tid, None)
                    return True

            # Cache the negative result so subsequent requests don't hit the DB for 5 minutes
            self._non_admin_cache[tid] = time.time() + self._admin_cache_ttl
        except Exception as e:
            logger.warning(f"Error checking admin in DB for telegram_id {telegram_id}: {e}")

        return False

    def get_play_url(self) -> str:
        """Return full, sanitized Main Mini App URL with cache buster to guarantee iOS/Android WebKit fresh loads."""
        base = clean_url(getattr(settings, "MINI_APP_URL", "https://fxtdm-frontend.onrender.com"))
        import time
        buster = int(time.time())
        sep = "&" if "?" in base else "?"
        return f"{base}{sep}v={buster}"

    def get_admin_url(self) -> str:
        """Return full and sanitized Admin Panel URL with cache buster to force fresh Telegram WebApp loads."""
        custom_url = getattr(settings, "ADMIN_PANEL_URL", None)
        if custom_url:
            base = clean_url(custom_url)
        else:
            mini_app = clean_url(getattr(settings, "MINI_APP_URL", "https://fxtdm-frontend.onrender.com"))
            base = f"{mini_app.rstrip('/')}/admin"

        import time
        buster = int(time.time())
        sep = "&" if "?" in base else "?"
        return f"{base}{sep}v={buster}"

    def get_menu_buttons(self) -> List[Dict[str, Any]]:
        """Return the current menu buttons (from in-memory cache)."""
        return [dict(b) for b in self._cache]

    def set_menu(self, buttons: List[Dict[str, Any]]) -> None:
        """Update in-memory menu cache with sanitized items."""
        sanitized = []
        for btn in buttons:
            item = dict(btn)
            btype = item.get("button_type", "action")
            payload = item.get("payload", "")

            if btype == "webapp":
                item["payload"] = clean_url(payload)
            elif btype == "action" and not payload:
                item["payload"] = "play"

            sanitized.append(item)

        self._cache = sanitized
        self._is_initialized = True

    def reset_to_defaults(self) -> List[Dict[str, Any]]:
        """Reset menu back to factory defaults."""
        defaults = [dict(b) for b in DEFAULT_BOT_MENU]
        defaults[0]["payload"] = clean_url(settings.MINI_APP_URL)
        self.set_menu(defaults)
        return defaults

    def build_main_keyboard(
        self,
        lang: str = "uz",
        is_admin: bool = False,
        telegram_id: Optional[int] = None
    ) -> ReplyKeyboardMarkup:
        """
        Dynamically assemble ReplyKeyboardMarkup based on admin settings and user language.
        If is_admin is True (or telegram_id belongs to an active admin), injects the '🛡️ Admin Panel' button.
        """
        if not is_admin and telegram_id:
            is_admin = self.is_admin_sync(telegram_id)

        buttons = [b for b in self._cache if b.get("is_active", True)]
        if not buttons:
            buttons = DEFAULT_BOT_MENU

        # Group by row
        rows_dict: Dict[int, List[KeyboardButton]] = {}
        for idx, btn in enumerate(buttons):
            row_idx = btn.get("row")
            if row_idx is None:
                # Default smart row assignment: first item row 0, then 2 per row
                row_idx = 0 if idx == 0 else ((idx - 1) // 2 + 1)

            text_key = f"text_{lang}"
            btn_text = btn.get(text_key) or btn.get("text_uz") or btn.get("text_ru") or btn.get("text_en") or "Menu"
            btn_type = btn.get("button_type", "action")
            payload = btn.get("payload", "")

            if btn_type == "webapp":
                target_url = self.get_play_url() if (not payload or "fxtdm" in payload or payload == "play") else clean_url(payload)
                kb_btn = KeyboardButton(text=btn_text, web_app=WebAppInfo(url=target_url))
            else:
                # Action or external URL button
                kb_btn = KeyboardButton(text=btn_text)

            if row_idx not in rows_dict:
                rows_dict[row_idx] = []
            rows_dict[row_idx].append(kb_btn)

        # Inject Admin Panel button only for verified system admins
        if is_admin:
            admin_labels = {
                "uz": "🛡️ Admin Panel",
                "ru": "🛡️ Админ Панель",
                "en": "🛡️ Admin Panel"
            }
            admin_btn_text = admin_labels.get(lang, "🛡️ Admin Panel")
            admin_url = self.get_admin_url()
            admin_kb_btn = KeyboardButton(text=admin_btn_text, web_app=WebAppInfo(url=admin_url))

            sorted_rows = sorted(rows_dict.keys())
            if sorted_rows:
                last_row = sorted_rows[-1]
                # If the last row only has 1 button, pair with it side-by-side
                if len(rows_dict[last_row]) == 1:
                    rows_dict[last_row].append(admin_kb_btn)
                else:
                    rows_dict[last_row + 1] = [admin_kb_btn]
            else:
                rows_dict[0] = [admin_kb_btn]

        keyboard = [rows_dict[r] for r in sorted(rows_dict.keys())]
        if not keyboard:
            keyboard = [[KeyboardButton(text="🎮 1v1 Arena")]]

        placeholders = {
            "uz": "Quyidagi menyudan tanlang...",
            "ru": "Выберите действие из меню...",
            "en": "Select an option from the menu..."
        }

        return ReplyKeyboardMarkup(
            keyboard=keyboard,
            resize_keyboard=True,
            is_persistent=True,
            input_field_placeholder=placeholders.get(lang, "Quyidagi menyudan tanlang...")
        )

    def match_action(self, user_text: str) -> Tuple[Optional[str], Optional[Dict[str, Any]]]:
        """
        Dynamically resolve user input text to a configured bot action or button type.
        Returns (action_type, button_dict) or (None, None).
        """
        if not user_text:
            return None, None

        cleaned_text = normalize_text(user_text)

        # Admin Panel check
        if any(w in cleaned_text for w in ["admin panel", "админ панель", "/admin", "adminpanel", "админка"]):
            return "admin_panel", None

        # 1. Exact match with any language version of active buttons in DB
        for btn in self._cache:
            if not btn.get("is_active", True):
                continue

            btn_uz = normalize_text(btn.get("text_uz"))
            btn_ru = normalize_text(btn.get("text_ru"))
            btn_en = normalize_text(btn.get("text_en"))

            if cleaned_text in (btn_uz, btn_ru, btn_en):
                btype = btn.get("button_type", "action")
                payload = (btn.get("payload") or "").strip()
                if btype == "webapp":
                    return "play", btn
                elif btype == "url":
                    return "url", btn
                elif btype == "action":
                    return (payload if payload else "play"), btn

        # 2. Semantic / Fuzzy keyword fallbacks for standard actions
        # Arena / 1v1 Matches
        if any(w in cleaned_text for w in ["tdm arena", "1v1 arena", "arena", "duel", "matchlar", "дуэли", "арена", "1v1 match", "jang", "1v1"]):
            return "arena", None

        # Referrals / Invite Friends
        if any(w in cleaned_text for w in ["taklif", "referal", "referral", "пригласить", "реферал", "invite", "do'stlarni taklif"]):
            return "referrals", None

        # Leaderboard (check before other generic actions)
        if any(w in cleaned_text for w in ["reyting", "рейтинг", "leaderboard", "top o'yin", "top", "global reyting"]):
            return "leaderboard", None

        # Rules
        if any(w in cleaned_text for w in ["qoida", "qo'llan", "правил", "инструкц", "rule", "guide"]):
            return "rules", None

        # Profile
        if any(w in cleaned_text for w in ["profil", "профиль", "profile", "akkaunt", "mening"]):
            return "profile", None

        # AI Assistant / Coach
        if any(w in cleaned_text for w in ["ai yordamchi", "ai murabbiy", "ai тренер", "ai coach", "ai assistant", "deepseek", "hakam ai", "murabbiy"]):
            return "ai_assistant", None

        # Settings
        if any(w in cleaned_text for w in ["sozlama", "настройк", "settings", "tilni", "язык"]):
            return "settings", None

        # Play / Arena / Mini App
        if any(w in cleaned_text for w in ["fx arena", "mini app", "1v1 arena", "arena (play)", "o'ynash", "играть", "play", "tapper", "tma", "boshlash"]):
            return "play", None

        return None, None


bot_menu_service = BotMenuService()
