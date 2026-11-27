from aiogram import Router, F
from aiogram.types import Message

from app.bot.utils import get_user_language, set_user_language
from app.bot.locales import get_text, LOCALES
from app.services.bot_menu_service import bot_menu_service
from app.bot.keyboards import (
    get_settings_keyboard,
    get_language_keyboard,
    get_main_keyboard,
    async_get_main_keyboard
)

router = Router()

# Match settings button across all languages
SETTINGS_BUTTON_TEXTS = [
    LOCALES["uz"]["btn_settings"],
    LOCALES["ru"]["btn_settings"],
    LOCALES["en"]["btn_settings"],
    "⚙️ Sozlamalar", "⚙️ Настройки", "⚙️ Settings"
]

# Match language button across all languages
LANGUAGE_BUTTON_TEXTS = [
    LOCALES["uz"]["btn_language"],
    LOCALES["ru"]["btn_language"],
    LOCALES["en"]["btn_language"],
    "🌐 Tilni tanlash", "🌐 Выбор языка", "🌐 Select Language"
]


from aiogram.filters import Filter

class SettingsActionFilter(Filter):
    """Aiogram 3 filter for settings button."""
    async def __call__(self, message: Message) -> bool:
        if not message.text:
            return False
        action, _ = bot_menu_service.match_action(message.text)
        return action == "settings"


@router.message(SettingsActionFilter())
@router.message(F.text.func(lambda t: bot_menu_service.match_action(t)[0] == "settings"))
@router.message(F.text.in_(SETTINGS_BUTTON_TEXTS))
async def handle_settings_menu(message: Message):
    """Display Settings submenu."""
    lang = await get_user_language(message.from_user.id)
    text = get_text("settings_menu", lang)
    keyboard = get_settings_keyboard(lang)
    
    await message.answer(text, reply_markup=keyboard, parse_mode="Markdown")


@router.message(F.text.in_(LANGUAGE_BUTTON_TEXTS))
async def handle_select_language_menu(message: Message):
    """Display Language selector menu."""
    lang = await get_user_language(message.from_user.id)
    text = get_text("select_language", lang)
    keyboard = get_language_keyboard(lang)
    
    await message.answer(text, reply_markup=keyboard, parse_mode="Markdown")


@router.message(F.text.in_([
    LOCALES["uz"]["lang_uz"],
    LOCALES["ru"]["lang_ru"],
    LOCALES["en"]["lang_en"],
    "🇺🇿 O'zbekcha", "🇷🇺 Русский", "🇬🇧 English"
]))
async def handle_language_choice(message: Message):
    """Process language selection and save to DB."""
    text = message.text
    if "O'zbekcha" in text:
        selected_lang = "uz"
    elif "Русский" in text:
        selected_lang = "ru"
    elif "English" in text:
        selected_lang = "en"
    else:
        selected_lang = "uz"
        
    await set_user_language(message.from_user.id, selected_lang)
    
    confirmation = get_text("language_changed", selected_lang)
    main_kb = await async_get_main_keyboard(selected_lang, telegram_id=message.from_user.id)
    
    await message.answer(confirmation, reply_markup=main_kb, parse_mode="Markdown")
