import logging
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo

from app.services.bot_menu_service import bot_menu_service
from app.bot.utils import get_user_language

logger = logging.getLogger(__name__)

router = Router()


@router.message(Command("match"))
async def handle_match_info(message: Message):
    """
    Handle legacy /match command by guiding user to the V2 Mini App ecosystem.
    (1v1 duels and ELO have been permanently superseded by 3D Tapper, Gacha & Tasks).
    """
    lang = await get_user_language(message.from_user.id)
    play_url = bot_menu_service.get_play_url()

    messages = {
        "uz": (
            "🎮 **FX ARENA — Yangilangan Gamifikatsiya Ekosistemasi:**\n\n"
            "Platforma V2 arxitekturasiga to'liq o'tkazildi!\n"
            "Eski 1v1 duellar o'rniga quyidagi imkoniyatlar faol:\n"
            "🪙 **3D Oltin Tanga (Tap-to-Earn)** — FX Coins to'plash va energiya balansi,\n"
            "🎴 **25-talik Sirli Kartalar (Mystery Grid)** — Noyob golografik PUBG kartalarini ochish,\n"
            "🎁 **Omad Barabani (Lucky Spin)** — UC vaucherlari, bonus spinlar va sandiqlar,\n"
            "📋 **Vazifalar & Missiyalar** — AI tekshiruvli topshiriqlarni bajarish.\n\n"
            "Ilovani ochish uchun pastdagi tugmani bosing! 🚀"
        ),
        "ru": (
            "🎮 **FX ARENA — Обновленная Игровая Экосистема:**\n\n"
            "Платформа полностью переведена на архитектуру V2!\n"
            "Вместо устаревших 1v1 дуэлей теперь доступны:\n"
            "🪙 **3D Tap-to-Earn монета** — добыча FX Coins и управление энергией,\n"
            "🎴 **Сетка 25 Карт (Mystery Grid)** — коллекционирование редких PUBG карт,\n"
            "🎁 **Колесо Фортуны** — выигрыш UC ваучеров, спинов и сундуков,\n"
            "📋 **Задания & Миссии** — выполнение миссий с мгновенной проверкой AI.\n\n"
            "Нажмите кнопку ниже, чтобы открыть Mini App! 🚀"
        ),
        "en": (
            "🎮 **FX ARENA — Enhanced Gaming Ecosystem:**\n\n"
            "Platform has fully upgraded to V2 architecture!\n"
            "Features available:\n"
            "🪙 **3D Tap-to-Earn Coin** — Mine FX Coins & manage energy,\n"
            "🎴 **25 Mystery Grid Cards** — Collect rare holographic PUBG cards,\n"
            "🎁 **Lucky Wheel** — Win UC vouchers, bonus spins and crates,\n"
            "📋 **Missions & Tasks** — Complete missions with AI verification.\n\n"
            "Click below to launch the Mini App! 🚀"
        )
    }

    text = messages.get(lang, messages["uz"])
    inline_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎮 FX ARENA (Mini App)", web_app=WebAppInfo(url=play_url))]
    ])

    await message.answer(text, reply_markup=inline_kb, parse_mode="Markdown")


@router.message(F.photo)
async def handle_unprompted_photo(message: Message):
    """
    Handle photos sent outside of active AI coach sessions.
    Directs players to complete tasks directly in the Mini App or consult AI Coach.
    """
    lang = await get_user_language(message.from_user.id)
    play_url = bot_menu_service.get_play_url()

    messages = {
        "uz": (
            "📸 **Skrinshot qabul qilindi!**\n\n"
            "• **Missiya / Topshiriq skrinshoti:** Ijtimoiy tarmoq obuna skrinshotlarini bevosita "
            "**Mini App > Topshiriqlar** bo'limida yuklang — u yerda OpenAI Vision avtomatik tekshirib tanga beradi.\n"
            "• **AI Murabbiy:** PUBG Mobile sozlamalari yoki taktik maslahat olish uchun "
            "avval bosh menyudan **🤖 AI Murabbiy** bo'limini tanlang.\n\n"
            "Mini Appni ochish uchun pastdagi tugmani bosing:"
        ),
        "ru": (
            "📸 **Скриншот получен!**\n\n"
            "• **Скриншот задания:** Загружайте скриншоты подписок непосредственно в "
            "**Mini App > Задания** — там OpenAI Vision автоматически проверит их и начислит монеты.\n"
            "• **AI Тренер:** Для консультации по PUBG Mobile сначала выберите "
            "в главном меню **🤖 AI Тренер**.\n\n"
            "Нажмите кнопку ниже, чтобы открыть Mini App:"
        ),
        "en": (
            "📸 **Screenshot received!**\n\n"
            "• **Mission Screenshot:** Submit task screenshots directly in "
            "**Mini App > Tasks** — OpenAI Vision will verify them and grant coins.\n"
            "• **AI Coach:** To discuss PUBG Mobile settings or tactics, select "
            "**🤖 AI Coach** from the main menu first.\n\n"
            "Click below to open the Mini App:"
        )
    }

    text = messages.get(lang, messages["uz"])
    inline_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎮 FX ARENA (Mini App)", web_app=WebAppInfo(url=play_url))]
    ])

    await message.answer(text, reply_markup=inline_kb, parse_mode="Markdown")


@router.message(F.text)
async def handle_unrecognized_text(message: Message, state: FSMContext):
    """
    Smart Fallback Router:
    Catches free-form text sent outside active FSM or menus, and politely guides
    the player to launch the Mini App or submit Feedback / Support to Admin.
    """
    current_state = await state.get_state()
    if current_state is not None:
        return

    lang = await get_user_language(message.from_user.id)
    play_url = bot_menu_service.get_play_url()

    prompts = {
        "uz": (
            "👋 **Assalomu alaykum!**\n\n"
            "Sizda platforma bo'yicha savol, taklif yoki shikoyat bormi?\n"
            "Yoki o'yinni boshlamoqchimisiz?\n\n"
            "Kerakli bo'limni tanlash uchun quyidagi tugmalardan foydalaning:"
        ),
        "ru": (
            "👋 **Здравствуйте!**\n\n"
            "У вас есть вопрос, предложение или жалоба по платформе?\n"
            "Или вы хотите начать игру?\n\n"
            "Воспользуйтесь кнопками ниже:"
        ),
        "en": (
            "👋 **Hello!**\n\n"
            "Do you have a question, suggestion, or complaint about the platform?\n"
            "Or do you want to play?\n\n"
            "Please use the buttons below:"
        )
    }

    btn_labels = {
        "uz": {"play": "🎮 FX ARENA (Mini App)", "feedback": "📨 Shikoyat yoki Taklif Yuborish"},
        "ru": {"play": "🎮 FX ARENA (Играть)", "feedback": "📨 Отправить Жалобу / Идею"},
        "en": {"play": "🎮 FX ARENA (Play)", "feedback": "📨 Submit Feedback / Support"},
    }

    labels = btn_labels.get(lang, btn_labels["uz"])
    inline_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=labels["play"], web_app=WebAppInfo(url=play_url))],
        [InlineKeyboardButton(text=labels["feedback"], callback_data="open_feedback_hub")]
    ])

    await message.answer(prompts.get(lang, prompts["uz"]), reply_markup=inline_kb, parse_mode="Markdown")
