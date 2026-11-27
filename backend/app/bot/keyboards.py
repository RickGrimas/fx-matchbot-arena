from typing import Optional
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, WebAppInfo
from app.bot.locales import get_text, LOCALES
from app.core.config import settings
from app.services.bot_menu_service import bot_menu_service, clean_url

# WebApp URL (uses MINI_APP_URL from environment or fallback)
MINI_APP_URL = clean_url(getattr(settings, "MINI_APP_URL", "https://fxtdm-frontend.onrender.com"))


def get_main_keyboard(
    lang: str = "uz",
    telegram_id: Optional[int] = None,
    is_admin: Optional[bool] = None
) -> ReplyKeyboardMarkup:
    """Generate Main Menu keyboard dynamically configured by Admin Panel settings, with admin-only controls."""
    if is_admin is None and telegram_id is not None:
        is_admin = bot_menu_service.is_admin_sync(telegram_id)
    elif is_admin is None:
        is_admin = False
    return bot_menu_service.build_main_keyboard(lang=lang, is_admin=is_admin)


async def async_get_main_keyboard(
    lang: str = "uz",
    telegram_id: Optional[int] = None
) -> ReplyKeyboardMarkup:
    """Asynchronously generate Main Menu keyboard with fresh DB admin verification."""
    is_admin = await bot_menu_service.is_admin(telegram_id) if telegram_id else False
    return bot_menu_service.build_main_keyboard(lang=lang, is_admin=is_admin)



def get_settings_keyboard(lang: str = "uz") -> ReplyKeyboardMarkup:
    """Generate Settings Submenu keyboard with Language option and Back button."""
    t = lambda key: get_text(key, lang)
    
    keyboard = [
        [KeyboardButton(text=t("btn_language"))],
        [KeyboardButton(text=t("btn_back"))]
    ]
    placeholders = {
        "uz": "Sozlamalarni tanlang...",
        "ru": "Выберите настройки...",
        "en": "Select settings..."
    }
    return ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder=placeholders.get(lang, "Sozlamalarni tanlang...")
    )


def get_language_keyboard(lang: str = "uz") -> ReplyKeyboardMarkup:
    """Generate Language Selection keyboard with Back button."""
    t = lambda key: get_text(key, lang)
    
    keyboard = [
        [KeyboardButton(text=LOCALES["uz"]["lang_uz"]), KeyboardButton(text=LOCALES["ru"]["lang_ru"])],
        [KeyboardButton(text=LOCALES["en"]["lang_en"])],
        [KeyboardButton(text=t("btn_back"))]
    ]
    return ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder="Tilni tanlang / Выберите язык / Select language"
    )


def get_back_keyboard(lang: str = "uz") -> ReplyKeyboardMarkup:
    """Generate simple keyboard with only Back button."""
    t = lambda key: get_text(key, lang)
    
    keyboard = [
        [KeyboardButton(text=t("btn_back"))]
    ]
    return ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder=t("btn_back")
    )


def get_ai_chat_keyboard(lang: str = "uz") -> ReplyKeyboardMarkup:
    """Generate keyboard for active AI Chat session."""
    cancel_texts = {
        "uz": "❌ Muloqotni yakunlash",
        "ru": "❌ Завершить диалог",
        "en": "❌ End Conversation"
    }
    btn_text = cancel_texts.get(lang, cancel_texts["uz"])
    keyboard = [
        [KeyboardButton(text=btn_text)],
        [KeyboardButton(text=get_text("btn_back", lang))]
    ]
    return ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True,
        is_persistent=True,
        input_field_placeholder=btn_text
    )


def get_contact_request_keyboard(lang: str = "uz") -> ReplyKeyboardMarkup:
    """Generate keyboard requesting user contact with single prominent share button."""
    btn_text = get_text("btn_share_contact", lang)
    keyboard = [
        [KeyboardButton(text=btn_text, request_contact=True)]
    ]
    placeholders = {
        "uz": "📱 Telefon raqamingizni yuboring...",
        "ru": "📱 Отправьте ваш контакт...",
        "en": "📱 Send your contact..."
    }
    return ReplyKeyboardMarkup(
        keyboard=keyboard,
        resize_keyboard=True,
        one_time_keyboard=True,
        is_persistent=True,
        input_field_placeholder=placeholders.get(lang, "📱 Telefon raqamingizni yuboring...")
    )


def is_exit_ai_button(text: str) -> bool:
    """Check if text signals ending the AI session."""
    exit_markers = [
        "❌ Muloqotni yakunlash", "❌ Завершить диалог", "❌ End Conversation",
        "/stop", "/cancel", "/exit", "stop", "cancel", "exit"
    ]
    return text in exit_markers or is_back_button(text)


def is_back_button(val) -> bool:
    """Check if the pressed button text is any variation of the Back button (accepts str or Message)."""
    text = val.text if hasattr(val, "text") else (val if isinstance(val, str) else "")
    if not text:
        return False
    back_texts = [
        LOCALES["uz"]["btn_back"],
        LOCALES["ru"]["btn_back"],
        LOCALES["en"]["btn_back"],
        "⬅️ Ortga", "⬅️ Назад", "⬅️ Back", "Ortga", "Назад", "Back"
    ]
    return text.strip() in back_texts

