import io
import base64
import logging
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import Message

from app.bot.utils import get_user_language
from app.bot.locales import LOCALES
from app.bot.keyboards import (
    get_main_keyboard,
    async_get_main_keyboard,
    get_ai_chat_keyboard,
    is_exit_ai_button,
)
from app.services.ai.deepseek_service import deepseek_referee_service
from app.services.ai.openai_vision_service import openai_vision_service
from app.services.bot_menu_service import bot_menu_service

logger = logging.getLogger(__name__)

router = Router()


class AiAssistantStates(StatesGroup):
    chatting = State()


AI_BUTTON_TEXTS = [
    LOCALES["uz"]["btn_ai_assistant"],
    LOCALES["ru"]["btn_ai_assistant"],
    LOCALES["en"]["btn_ai_assistant"],
    "🤖 AI Murabbiy", "🤖 AI Тренер", "🤖 AI Tactical Coach",
    "🤖 AI Yordamchi", "🤖 AI Помощник", "🤖 AI Assistant"
]


WELCOME_MESSAGES = {
    "uz": (
        "🤖 **FX ARENA AI Taktik Murabbiy & Kiber Maslahatchi** ga xush kelibsiz!\n\n"
        "Men — PUBG Mobile bo'yicha professional o'yin murabbiyiman. "
        "Sizga qurollar recoil nazorati, giroskop va sezgirlik (sensitivity), "
        "yaqin jang (close-range) harakatlari hamda FX ARENA ekotizimi bo'yicha yordam beraman.\n\n"
        "🎯 **Qurol, giroskop yoki o'yin taktikasi bo'yicha savolingizni bering!**\n\n"
        "Muloqotni yakunlash uchun pastdagi **❌ Muloqotni yakunlash** tugmasini bosing."
    ),
    "ru": (
        "🤖 **Добро пожаловать к AI Тактическому Тренеру FX ARENA!**\n\n"
        "Я — ваш персональный киберспортивный наставник по PUBG Mobile. "
        "Помогу настроить чувствительность и гироскоп, улучшить спрей M416, "
        "освоить техники ближнего боя и разобраться в экосистеме FX ARENA.\n\n"
        "🎯 **Задайте вопрос по оружию, гироскопу или тактике игры!**\n\n"
        "Для выхода нажмите кнопку **❌ Завершить диалог** ниже."
    ),
    "en": (
        "🤖 **Welcome to FX ARENA AI Tactical Coach!**\n\n"
        "I am your personal PUBG Mobile esports mentor. "
        "I can help you master spray recoil, calibrate gyro and sensitivity, "
        "sharpen close-range tactics, and navigate FX ARENA rewards.\n\n"
        "🎯 **Ask any question about weapons, settings or combat tactics!**\n\n"
        "To exit, click the **❌ End Conversation** button below."
    )
}

EXIT_MESSAGES = {
    "uz": "🏠 **AI Murabbiy bilan muloqot yakunlandi. Bosh menyuga qaytdingiz.**",
    "ru": "🏠 **Диалог с тренером завершён. Вы вернулись в Главное Меню.**",
    "en": "🏠 **Coach session ended. Returned to Main Menu.**"
}


from aiogram.filters import Filter

class AiActionFilter(Filter):
    """Aiogram 3 filter for AI Assistant button."""
    async def __call__(self, message: Message) -> bool:
        if not message.text:
            return False
        action, _ = bot_menu_service.match_action(message.text)
        return action == "ai_assistant"


@router.message(AiActionFilter())
@router.message(F.text.func(lambda t: bot_menu_service.match_action(t)[0] == "ai_assistant"))
@router.message(F.text.in_(AI_BUTTON_TEXTS))
@router.message(Command("ai"))
async def start_ai_session(message: Message, state: FSMContext):
    """Enter interactive AI chat mode with DeepSeek Referee."""
    lang = await get_user_language(message.from_user.id)
    await state.set_state(AiAssistantStates.chatting)
    
    welcome_text = WELCOME_MESSAGES.get(lang, WELCOME_MESSAGES["uz"])
    kb = get_ai_chat_keyboard(lang)
    
    await message.answer(welcome_text, reply_markup=kb, parse_mode="Markdown")


@router.message(AiAssistantStates.chatting, F.text)
async def handle_ai_chat_message(message: Message, state: FSMContext):
    """Process user message in active AI session."""
    lang = await get_user_language(message.from_user.id)
    user_text = message.text.strip()

    # Check if user wants to exit
    if is_exit_ai_button(user_text):
        await state.clear()
        exit_msg = EXIT_MESSAGES.get(lang, EXIT_MESSAGES["uz"])
        main_kb = await async_get_main_keyboard(lang, telegram_id=message.from_user.id)
        await message.answer(exit_msg, reply_markup=main_kb, parse_mode="Markdown")
        return

    # Trigger Telegram typing status
    try:
        await message.bot.send_chat_action(chat_id=message.chat.id, action="typing")
    except Exception:
        pass

    # Call DeepSeek Chief Referee service
    ai_reply = await deepseek_referee_service.chat(
        telegram_id=message.from_user.id,
        user_message=user_text,
        language=lang
    )

    try:
        await message.answer(ai_reply, parse_mode="Markdown")
    except Exception:
        # Fallback to unparsed text if markdown entity parse fails
        await message.answer(ai_reply)


@router.message(AiAssistantStates.chatting, F.photo)
async def handle_ai_screenshot_in_chat(message: Message, state: FSMContext):
    """Handle match screenshot sent during AI conversation for instant Vision analysis."""
    lang = await get_user_language(message.from_user.id)

    waiting_text = {
        "uz": "🔍 **Skrinshot qabul qilindi. AI Vision orqali tahlil qilinmoqda, kuting...**",
        "ru": "🔍 **Скриншот принят. Анализирую через AI Vision, пожалуйста подождите...**",
        "en": "🔍 **Screenshot received. Analyzing via AI Vision, please wait...**"
    }
    status_msg = await message.answer(waiting_text.get(lang, waiting_text["uz"]), parse_mode="Markdown")

    try:
        # Download highest resolution photo
        photo = message.photo[-1]
        file_io = io.BytesIO()
        await message.bot.download(photo.file_id, destination=file_io)
        file_bytes = file_io.getvalue()

        # Convert to base64
        b64_img = f"data:image/jpeg;base64,{base64.b64encode(file_bytes).decode('utf-8')}"

        # Run OpenAI Vision check
        vision_result = await openai_vision_service.verify_match_screenshot(
            match_id=0,  # Generic screenshot inspection
            image_base64=b64_img,
            expected_code=None
        )

        decision_icons = {
            "verified": "✅ TASDIQLANDI (VERIFIED)",
            "disputed": "⚠️ SHUBHALI / DISPUTE",
            "rejected": "❌ RAD ETILDI (REJECTED)"
        }

        icon = decision_icons.get(vision_result.decision, "⚖️ TEKSHIRILDI")
        host_name = vision_result.host_player.name or "1-O'yinchi"
        host_kills = vision_result.host_player.kills if vision_result.host_player.kills is not None else "?"
        guest_name = vision_result.guest_player.name or "2-O'yinchi"
        guest_kills = vision_result.guest_player.kills if vision_result.guest_player.kills is not None else "?"
        detected_code = vision_result.detected_verifier_code or "Topilmadi"

        report_text = (
            f"🔍 **AI Vision Hakam Xulosasi:**\n\n"
            f"📌 **Holat:** {icon}\n"
            f"🔢 **Topilgan Anti-Cheat Kod:** `{detected_code}`\n"
            f"🎮 **O'yin rejimi:** {'PUBG TDM' if vision_result.is_pubg_screenshot else 'Noma`lum/Boshqa'}\n"
            f"📊 **Hisob:** {host_name} (**{host_kills}**) — {guest_name} (**{guest_kills}**)\n"
            f"🏆 **G'olib:** **{vision_result.winner.upper()}**\n"
            f"🛡️ **Ishonchlilik ko'rsatkichi:** {int(vision_result.confidence_score * 100)}%\n"
            f"📝 **Izoh:** {vision_result.reason}\n\n"
            f"Savollaringiz bo'lsa yozing yoki **❌ Muloqotni yakunlash** tugmasini bosing."
        )

        await status_msg.edit_text(report_text, parse_mode="Markdown")

    except Exception as e:
        logger.exception(f"Error analyzing photo via Vision in chat: {e}")
        err_text = {
            "uz": f"⚠️ Skrinshotni tekshirishda xatolik yuz berdi: {str(e)}",
            "ru": f"⚠️ Ошибка при анализе скриншота: {str(e)}",
            "en": f"⚠️ Error inspecting screenshot: {str(e)}"
        }
        await status_msg.edit_text(err_text.get(lang, err_text["uz"]))
