import html
import logging
from datetime import datetime, timedelta
from typing import Optional

from aiogram import Router, F, Bot
from aiogram.filters import Command, Filter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from sqlalchemy import select, func

from app.db.session import AsyncSessionLocal
from app.models.user_bug_report import UserBugReport, UserFeedback
from app.models.user import User
from app.bot.utils import get_user_language, get_or_create_user
from app.bot.keyboards import async_get_main_keyboard
from app.services.bot_menu_service import bot_menu_service
from app.core.config import settings

logger = logging.getLogger("fxtdm.feedback")
router = Router()

HEAD_ADMIN_TELEGRAM_ID = 843508714


class FeedbackStates(StatesGroup):
    choosing_type = State()
    choosing_category = State()
    entering_description = State()
    uploading_screenshot = State()


# Backward compatibility alias
BugReportStates = FeedbackStates


# Main Report Types
REPORT_TYPE_LABELS = {
    "suggestion": {"uz": "💡 Taklif & Yangi G'oya", "ru": "💡 Идея / Предложение", "en": "💡 Suggestion / Idea"},
    "complaint": {"uz": "⚠️ Shikoyat & E'tiroz", "ru": "⚠️ Жалоба / Претензия", "en": "⚠️ Complaint / Issue"},
    "bug": {"uz": "🛠️ Texnik Xatolik (Bug)", "ru": "🛠️ Техническая Ошибка", "en": "🛠️ Technical Bug"},
}

# Category labels mapping by report type
CATEGORIES_BY_TYPE = {
    "suggestion": {
        "gameplay": {"uz": "🎮 O'yin & Musobaqalar", "ru": "🎮 Игра и Турниры", "en": "🎮 Gameplay & Tournaments"},
        "rewards": {"uz": "🪙 Tangalar & Sovrinlar", "ru": "🪙 Монеты и Награды", "en": "🪙 Coins & Rewards"},
        "features": {"uz": "📱 Bot & TMA Qulayligi", "ru": "📱 Удобство Бота / TMA", "en": "📱 Bot & App Features"},
        "other": {"uz": "💡 Boshqa Yangi G'oya", "ru": "💡 Другая Идея", "en": "💡 Other Idea"},
    },
    "complaint": {
        "balance": {"uz": "👤 Akkaunt & Balans", "ru": "👤 Аккаунт и Баланс", "en": "👤 Account & Balance"},
        "dispute": {"uz": "⚖️ Adolatsizlik / Nizo", "ru": "⚖️ Несправедливость", "en": "⚖️ Dispute / Unfairness"},
        "moderation": {"uz": "🛡️ Qoidabuzarlik", "ru": "🛡️ Модерация", "en": "🛡️ Moderation"},
        "other": {"uz": "❓ Boshqa E'tiroz", "ru": "❓ Другая Жалоба", "en": "❓ Other Complaint"},
    },
    "bug": {
        "wheel": {"uz": "🎡 Omad Barabani", "ru": "🎡 Колесо Удачи", "en": "🎡 Lucky Wheel"},
        "tap_coin": {"uz": "🪙 3D Oltin Tanga", "ru": "🪙 3D Монета", "en": "🪙 3D Gold Coin"},
        "cards": {"uz": "🎴 Gacha Kartalar", "ru": "🎴 Карточки Гача", "en": "🎴 Gacha Cards"},
        "tasks": {"uz": "📋 Vazifalar & Missiyalar", "ru": "📋 Задания и Миссии", "en": "📋 Missions & Tasks"},
        "profile": {"uz": "👤 Profil & Balans", "ru": "👤 Профиль и Баланс", "en": "👤 Profile & Balance"},
        "other": {"uz": "❓ Boshqa Muammo", "ru": "❓ Другая Ошибка", "en": "❓ Other Bug"},
    }
}


def get_report_type_keyboard(lang: str = "uz") -> InlineKeyboardMarkup:
    """Build root report type selection keyboard."""
    cancel_text = "❌ Bekor qilish" if lang == "uz" else ("❌ Отмена" if lang == "ru" else "❌ Cancel")
    l = lambda t: REPORT_TYPE_LABELS[t].get(lang, REPORT_TYPE_LABELS[t]["uz"])
    
    keyboard = [
        [InlineKeyboardButton(text=l("suggestion"), callback_data="feed_type:suggestion")],
        [InlineKeyboardButton(text=l("complaint"), callback_data="feed_type:complaint")],
        [InlineKeyboardButton(text=l("bug"), callback_data="feed_type:bug")],
        [InlineKeyboardButton(text=cancel_text, callback_data="feed_action:cancel")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_category_keyboard(report_type: str = "bug", lang: str = "uz") -> InlineKeyboardMarkup:
    """Build dynamic sub-category keyboard based on selected report type."""
    cats = CATEGORIES_BY_TYPE.get(report_type, CATEGORIES_BY_TYPE["bug"])
    cancel_text = "❌ Bekor qilish" if lang == "uz" else ("❌ Отмена" if lang == "ru" else "❌ Cancel")
    
    rows = []
    keys = list(cats.keys())
    for i in range(0, len(keys), 2):
        row = []
        k1 = keys[i]
        label1 = cats[k1].get(lang, cats[k1]["uz"])
        row.append(InlineKeyboardButton(text=label1, callback_data=f"feed_cat:{report_type}:{k1}"))
        if i + 1 < len(keys):
            k2 = keys[i + 1]
            label2 = cats[k2].get(lang, cats[k2]["uz"])
            row.append(InlineKeyboardButton(text=label2, callback_data=f"feed_cat:{report_type}:{k2}"))
        rows.append(row)
        
    rows.append([InlineKeyboardButton(text=cancel_text, callback_data="feed_action:cancel")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def get_screenshot_step_keyboard(lang: str = "uz") -> InlineKeyboardMarkup:
    """Build skip screenshot / cancel keyboard."""
    skip_text = "➡️ Skrinshotsiz davom etish" if lang == "uz" else ("➡️ Продолжить без скрина" if lang == "ru" else "➡️ Skip screenshot")
    cancel_text = "❌ Bekor qilish" if lang == "uz" else ("❌ Отмена" if lang == "ru" else "❌ Cancel")
    
    keyboard = [
        [InlineKeyboardButton(text=skip_text, callback_data="feed_action:skip_photo")],
        [InlineKeyboardButton(text=cancel_text, callback_data="feed_action:cancel")]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_cancel_only_keyboard(lang: str = "uz") -> InlineKeyboardMarkup:
    cancel_text = "❌ Bekor qilish" if lang == "uz" else ("❌ Отмена" if lang == "ru" else "❌ Cancel")
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=cancel_text, callback_data="feed_action:cancel")]])


class FeedbackActionFilter(Filter):
    """Aiogram 3 Filter for feedback button clicks."""
    async def __call__(self, message: Message) -> bool:
        if not message.text:
            return False
        action, _ = bot_menu_service.match_action(message.text)
        return action == "feedback"


FEEDBACK_BUTTON_TEXTS = [
    "📨 Shikoyat & Takliflar",
    "📨 Жалобы & Предложения",
    "📨 Feedback & Support",
    "Shikoyat & Takliflar",
    "Жалобы & Предложения",
    "Feedback & Support",
    "📨 Shikoyat va Takliflar",
]


async def _check_rate_limit(telegram_id: int) -> bool:
    """Check if player exceeded 2 reports per hour rate limit (Admins bypass limit)."""
    if telegram_id in (HEAD_ADMIN_TELEGRAM_ID, 123456789) or bot_menu_service.is_admin_sync(telegram_id):
        return False

    async with AsyncSessionLocal() as session:
        one_hour_ago = datetime.utcnow() - timedelta(hours=1)
        stmt = select(func.count(UserBugReport.id)).where(
            UserBugReport.telegram_id == telegram_id,
            UserBugReport.created_at >= one_hour_ago
        )
        res = await session.execute(stmt)
        recent_count = res.scalar() or 0
        return recent_count >= 2


async def _notify_rate_limit(message: Message, lang: str):
    """Notify player that they exceeded 2 requests per hour limit."""
    limit_msg = {
        "uz": "⚠️ <b>Limitga yetdingiz!</b>\n\nSiz so'nggi 1 soat ichida 2 ta murojaat yubordingiz. Iltimos, navbatdagisini birozdan keyin yuboring.",
        "ru": "⚠️ <b>Лимит превышен!</b>\n\nВы уже отправили 2 обращения за последний час. Пожалуйста, подождите немного перед отправкой нового.",
        "en": "⚠️ <b>Rate limit reached!</b>\n\nYou have already submitted 2 requests in the last hour. Please try again later."
    }
    await message.answer(limit_msg.get(lang, limit_msg["uz"]), parse_mode="HTML")


@router.message(FeedbackActionFilter())
@router.message(F.text.func(lambda t: bot_menu_service.match_action(t)[0] == "feedback"))
@router.message(F.text.in_(FEEDBACK_BUTTON_TEXTS))
@router.message(Command("feedback", "murojaat"))
@router.callback_query(F.data.in_(["open_feedback_hub", "open_bug_report"]))
async def start_feedback_hub(event: Message | CallbackQuery, state: FSMContext):
    """Entry point for complaints, suggestions and bug reports."""
    message = event.message if isinstance(event, CallbackQuery) else event
    user_id = event.from_user.id
    if isinstance(event, CallbackQuery):
        await event.answer()

    lang = await get_user_language(user_id)

    # Rate Limiting Check
    if await _check_rate_limit(user_id):
        await _notify_rate_limit(message, lang)
        return

    await state.clear()
    await state.set_state(FeedbackStates.choosing_type)

    prompt = {
        "uz": (
            "📨 <b>SHIKOYAT VA TAKLIFLAR BO'LIMI</b>\n\n"
            "Hurmatli o'yinchi, FX ARENA platformasini rivojlantirish bo'yicha taklifingiz, "
            "e'tirozingiz yoki tizimda xatolik bormi?\n\n"
            "Iltimos, murojaat turini tanlang:"
        ),
        "ru": (
            "📨 <b>РАЗДЕЛ ЖАЛОБ И ПРЕДЛОЖЕНИЙ</b>\n\n"
            "Уважаемый игрок, у вас есть предложения по улучшению FX ARENA, "
            "жалоба или вы столкнулись с ошибкой в системе?\n\n"
            "Пожалуйста, выберите тип обращения:"
        ),
        "en": (
            "📨 <b>FEEDBACK & SUPPORT DESK</b>\n\n"
            "Dear player, do you have suggestions for improving FX ARENA, "
            "a complaint, or did you encounter an issue in the system?\n\n"
            "Please select the request type:"
        )
    }

    await message.answer(
        prompt.get(lang, prompt["uz"]),
        reply_markup=get_report_type_keyboard(lang),
        parse_mode="HTML"
    )


# Direct shortcut command handlers (/taklif, /shikoyat, /bug) & plain text matching
SUGGESTION_TEXTS = [
    "💡 taklif & yangi g'oya", "taklif & yangi g'oya", "taklif", "yangi g'oya", "yangi g'oya taklif qilish",
    "💡 идея / предложение", "идея / предложение", "идея", "предложение",
    "💡 suggestion / idea", "suggestion / idea", "suggestion", "idea"
]
COMPLAINT_TEXTS = [
    "⚠️ shikoyat & e'tiroz", "shikoyat & e'tiroz", "shikoyat", "e'tiroz", "shikoyat qilish",
    "⚠️ жалоба / претензия", "жалоба / претензия", "жалоба", "претензия",
    "⚠️ complaint / issue", "complaint / issue", "complaint", "issue"
]
BUG_TEXTS = [
    "🛠️ texnik xatolik (bug)", "texnik xatolik (bug)", "texnik xatolik", "xatolik", "bug", "xato",
    "🛠️ техническая ошибка", "техническая ошибка", "ошибка", "баг",
    "🛠️ technical bug", "technical bug"
]


@router.message(Command("taklif", "idea", "suggestion"))
@router.message(F.text.func(lambda t: t and t.strip().lower() in SUGGESTION_TEXTS))
async def start_suggestion_direct(message: Message, state: FSMContext):
    """Direct shortcut for submitting a suggestion."""
    user_id = message.from_user.id
    lang = await get_user_language(user_id)
    if await _check_rate_limit(user_id):
        await _notify_rate_limit(message, lang)
        return
    await state.clear()
    await state.update_data(report_type="suggestion", report_type_title=REPORT_TYPE_LABELS["suggestion"].get(lang))
    await state.set_state(FeedbackStates.choosing_category)
    prompt = "💡 <b>TAKLIF VA YANGI G'OYA</b>\n\nIltimos, taklifingiz qaysi yo'nalishga tegishli ekanini tanlang:"
    await message.answer(prompt, reply_markup=get_category_keyboard("suggestion", lang), parse_mode="HTML")


@router.message(Command("shikoyat", "complaint"))
@router.message(F.text.func(lambda t: t and t.strip().lower() in COMPLAINT_TEXTS))
async def start_complaint_direct(message: Message, state: FSMContext):
    """Direct shortcut for submitting a complaint."""
    user_id = message.from_user.id
    lang = await get_user_language(user_id)
    if await _check_rate_limit(user_id):
        await _notify_rate_limit(message, lang)
        return
    await state.clear()
    await state.update_data(report_type="complaint", report_type_title=REPORT_TYPE_LABELS["complaint"].get(lang))
    await state.set_state(FeedbackStates.choosing_category)
    prompt = "⚠️ <b>SHIKOYAT VA E'TIROZ</b>\n\nIltimos, shikoyatingiz qaysi masalaga oidligini tanlang:"
    await message.answer(prompt, reply_markup=get_category_keyboard("complaint", lang), parse_mode="HTML")


@router.message(Command("bug", "xatolik", "report"))
@router.message(F.text.func(lambda t: t and t.strip().lower() in BUG_TEXTS))
async def start_bug_direct(message: Message, state: FSMContext):
    """Direct shortcut for reporting a bug."""
    user_id = message.from_user.id
    lang = await get_user_language(user_id)
    if await _check_rate_limit(user_id):
        await _notify_rate_limit(message, lang)
        return
    await state.clear()
    await state.update_data(report_type="bug", report_type_title=REPORT_TYPE_LABELS["bug"].get(lang))
    await state.set_state(FeedbackStates.choosing_category)
    prompt = "🛠️ <b>TEXNIK XATOLIK HAQIDA XABAR BERISH</b>\n\nXatolik qaysi bo'limda sodir bo'lganini tanlang:"
    await message.answer(prompt, reply_markup=get_category_keyboard("bug", lang), parse_mode="HTML")


@router.callback_query(F.data.in_(["feed_action:cancel", "bug_action:cancel"]))
async def cancel_feedback_flow(callback: CallbackQuery, state: FSMContext):
    """Cancel feedback flow and restore main keyboard."""
    lang = await get_user_language(callback.from_user.id)
    await state.clear()

    cancel_msg = {
        "uz": "❌ Murojaat bekor qilindi.",
        "ru": "❌ Обращение отменено.",
        "en": "❌ Request cancelled."
    }
    await callback.message.edit_text(cancel_msg.get(lang, cancel_msg["uz"]))
    main_kb = await async_get_main_keyboard(lang=lang, telegram_id=callback.from_user.id)
    await callback.message.answer(
        "Bosh menyu:" if lang == "uz" else ("Главное меню:" if lang == "ru" else "Main menu:"),
        reply_markup=main_kb
    )
    await callback.answer()


@router.callback_query(F.data.startswith("feed_type:"))
async def process_type_selection(callback: CallbackQuery, state: FSMContext):
    """User selected type (suggestion, complaint, bug). Move to category selection."""
    try:
        await callback.answer()
    except Exception:
        pass

    parts = callback.data.split(":")
    if len(parts) < 2:
        return
    report_type = parts[1]
    lang = await get_user_language(callback.from_user.id)
    type_title = REPORT_TYPE_LABELS.get(report_type, {}).get(lang, report_type)

    await state.update_data(report_type=report_type, report_type_title=type_title)
    await state.set_state(FeedbackStates.choosing_category)

    prompts = {
        "suggestion": {
            "uz": "💡 <b>TAKLIF VA YANGI G'OYA</b>\n\nTaklifingiz qaysi yo'nalishga tegishli ekanini tanlang:",
            "ru": "💡 <b>ИДЕЯ И ПРЕДЛОЖЕНИЕ</b>\n\nВыберите направление вашего предложения:",
            "en": "💡 <b>SUGGESTION & IDEA</b>\n\nSelect the area your suggestion relates to:"
        },
        "complaint": {
            "uz": "⚠️ <b>SHIKOYAT VA E'TIROZ</b>\n\nShikoyatingiz qaysi masalaga oid ekanini tanlang:",
            "ru": "⚠️ <b>ЖАЛОБА И ПРЕТЕНЗИЯ</b>\n\nВыберите категорию вашей жалобы:",
            "en": "⚠️ <b>COMPLAINT & ISSUE</b>\n\nSelect the subject of your complaint:"
        },
        "bug": {
            "uz": "🛠️ <b>TEXNIK XATOLIK</b>\n\nXatolik qaysi bo'limda sodir bo'lganini tanlang:",
            "ru": "🛠️ <b>ТЕХНИЧЕСКАЯ ОШИБКА</b>\n\nВыберите раздел, где произошла ошибка:",
            "en": "🛠️ <b>TECHNICAL BUG</b>\n\nSelect the section where the bug occurred:"
        }
    }

    t_prompt = prompts.get(report_type, prompts["bug"]).get(lang, prompts["bug"]["uz"])
    reply_kb = get_category_keyboard(report_type, lang)

    if callback.message:
        try:
            await callback.message.edit_text(
                t_prompt,
                reply_markup=reply_kb,
                parse_mode="HTML"
            )
        except Exception as e:
            logger.warning(f"Could not edit message in process_type_selection ({e}), sending new message fallback")
            await callback.message.answer(
                t_prompt,
                reply_markup=reply_kb,
                parse_mode="HTML"
            )


@router.callback_query(F.data.startswith(("feed_cat:", "bug_cat:")))
async def process_category_selection(callback: CallbackQuery, state: FSMContext):
    """Save selected category and prompt user for text description."""
    try:
        await callback.answer()
    except Exception:
        pass

    parts = callback.data.split(":")
    if callback.data.startswith("feed_cat:"):
        report_type = parts[1]
        category = parts[2] if len(parts) > 2 else "other"
    else:
        report_type = "bug"
        category = parts[1] if len(parts) > 1 else "other"

    lang = await get_user_language(callback.from_user.id)
    data = await state.get_data()
    report_type = data.get("report_type") or report_type
    type_title = REPORT_TYPE_LABELS.get(report_type, {}).get(lang, report_type)

    cat_dict = CATEGORIES_BY_TYPE.get(report_type, {}).get(category, {})
    cat_title = cat_dict.get(lang, category)

    await state.update_data(
        report_type=report_type,
        report_type_title=type_title,
        category=category,
        category_title=cat_title
    )
    await state.set_state(FeedbackStates.entering_description)

    prompts = {
        "suggestion": {
            "uz": (
                f"Yo'nalish: <b>{cat_title}</b>\n\n"
                "💡 <b>Taklif yoki yangi g'oyangizni batafsil yozing:</b>\n"
                "• Qanday yangi funksiya yoki qulaylik kiritishni istaysiz?\n"
                "• Bu o'yinchilarga qanday foyda beradi?\n\n"
                "<i>(Matn yoki ovozli xabar shaklida yuborishingiz mumkin)</i>"
            ),
            "ru": (
                f"Направление: <b>{cat_title}</b>\n\n"
                "💡 <b>Опишите вашу идею или предложение:</b>\n"
                "• Какую новую функцию вы хотите предложить?\n"
                "• Какую пользу это принесет игрокам?\n\n"
                "<i>(Вы можете отправить текст или голосовое сообщение)</i>"
            ),
            "en": (
                f"Category: <b>{cat_title}</b>\n\n"
                "💡 <b>Describe your suggestion or idea in detail:</b>\n"
                "• What feature or improvement would you like to see?\n"
                "• How will this benefit players?\n\n"
                "<i>(You can send text or voice message)</i>"
            )
        },
        "complaint": {
            "uz": (
                f"Mavzu: <b>{cat_title}</b>\n\n"
                "⚠️ <b>Shikoyat yoki e'tirozingizni batafsil yozing:</b>\n"
                "• Nima hodisa yuz berdi?\n"
                "• Qaysi jihatdan norozisiz?\n\n"
                "<i>(Matn yoki ovozli xabar shaklida yuborishingiz mumkin)</i>"
            ),
            "ru": (
                f"Тема: <b>{cat_title}</b>\n\n"
                "⚠️ <b>Подробно опишите вашу претензию или жалобу:</b>\n"
                "• Что произошло?\n"
                "• В чем заключается проблема?\n\n"
                "<i>(Вы можете отправить текст или голосовое сообщение)</i>"
            ),
            "en": (
                f"Topic: <b>{cat_title}</b>\n\n"
                "⚠️ <b>Describe your complaint or issue:</b>\n"
                "• What happened?\n"
                "• What went wrong?\n\n"
                "<i>(You can send text or voice message)</i>"
            )
        },
        "bug": {
            "uz": (
                f"Tanlangan bo'lim: <b>{cat_title}</b>\n\n"
                "🛠️ <b>Muammoni batafsil tasvirlab yozing:</b>\n"
                "• Nima qilmoqchi edingiz?\n"
                "• Qanday xatolik yoki qotish yuz berdi?\n\n"
                "<i>(Matn yoki ovozli xabar shaklida yuborishingiz mumkin)</i>"
            ),
            "ru": (
                f"Выбранный раздел: <b>{cat_title}</b>\n\n"
                "🛠️ <b>Подробно опишите возникшую ошибку:</b>\n"
                "• Что вы пытались сделать?\n"
                "• Какая ошибка произошла?\n\n"
                "<i>(Вы можете отправить текст или голосовое сообщение)</i>"
            ),
            "en": (
                f"Section: <b>{cat_title}</b>\n\n"
                "🛠️ <b>Describe the bug in detail:</b>\n"
                "• What were you trying to do?\n"
                "• What error occurred?\n\n"
                "<i>(You can send text or voice message)</i>"
            )
        }
    }

    desc_prompt = prompts.get(report_type, prompts["bug"]).get(lang, prompts["bug"]["uz"])
    reply_kb = get_cancel_only_keyboard(lang)

    if callback.message:
        try:
            await callback.message.edit_text(
                desc_prompt,
                reply_markup=reply_kb,
                parse_mode="HTML"
            )
        except Exception as e:
            logger.warning(f"Could not edit message in process_category_selection ({e}), sending new message fallback")
            await callback.message.answer(
                desc_prompt,
                reply_markup=reply_kb,
                parse_mode="HTML"
            )


@router.message(FeedbackStates.entering_description, F.text | F.voice)
async def process_description(message: Message, state: FSMContext):
    """Receive issue/suggestion description and prompt for optional screenshot."""
    lang = await get_user_language(message.from_user.id)

    voice_file_id = None
    if message.voice:
        voice_file_id = message.voice.file_id
        desc_text = f"[🎙️ Ovozli xabar / Voice note - duration {message.voice.duration}s]"
    else:
        desc_text = message.text.strip()

    if len(desc_text) < 5 and not voice_file_id:
        too_short = {
            "uz": "Iltimos, biroz to'liqroq ma'lumot bering (kamida 5 ta harf):",
            "ru": "Пожалуйста, опишите подробнее (минимум 5 символов):",
            "en": "Please provide a bit more detail (minimum 5 characters):"
        }
        await message.answer(too_short.get(lang, too_short["uz"]), reply_markup=get_cancel_only_keyboard(lang))
        return

    await state.update_data(description=desc_text, voice_file_id=voice_file_id)
    await state.set_state(FeedbackStates.uploading_screenshot)

    prompt = {
        "uz": (
            "📸 <b>Ajoyib! Murojaatingizni tasdiqlovchi rasm yoki skrinshot bormi?</b>\n\n"
            "Agar bo'lsa, iltimos rasmni yuboring.\n"
            "Agar rasm bo'lmasa, pastdagi tugma orqali to'g'ridan-to'g'ri yuboring:"
        ),
        "ru": (
            "📸 <b>Отлично! Есть ли скриншот или фото подтверждающее обращение?</b>\n\n"
            "Если есть, пожалуйста, отправьте фото.\n"
            "Если нет, нажмите кнопку ниже для продолжения:"
        ),
        "en": (
            "📸 <b>Great! Do you have a screenshot or image supporting your request?</b>\n\n"
            "If yes, please send the photo.\n"
            "If not, press the button below to proceed without it:"
        )
    }

    await message.answer(
        prompt.get(lang, prompt["uz"]),
        reply_markup=get_screenshot_step_keyboard(lang),
        parse_mode="HTML"
    )


@router.callback_query(F.data.in_(["feed_action:skip_photo", "bug_action:skip_photo"]))
async def skip_screenshot_submission(callback: CallbackQuery, state: FSMContext, bot: Bot):
    """Submit report without photo."""
    try:
        await callback.answer()
    except Exception:
        pass
    await finalize_and_save_feedback(
        user=callback.from_user,
        message_to_reply=callback.message,
        state=state,
        bot=bot,
        photo_file_id=None
    )


@router.message(FeedbackStates.uploading_screenshot, F.photo)
async def process_screenshot_submission(message: Message, state: FSMContext, bot: Bot):
    """Receive screenshot photo and finalize submission."""
    photo_file_id = message.photo[-1].file_id
    await finalize_and_save_feedback(
        user=message.from_user,
        message_to_reply=message,
        state=state,
        bot=bot,
        photo_file_id=photo_file_id
    )


@router.message(FeedbackStates.uploading_screenshot, F.document)
async def process_document_screenshot_submission(message: Message, state: FSMContext, bot: Bot):
    """Receive uncompressed image document (PNG/JPG) as screenshot."""
    doc = message.document
    mime = (doc.mime_type or "").lower()
    file_name = (doc.file_name or "").lower()
    is_image = mime.startswith("image/") or file_name.endswith((".png", ".jpg", ".jpeg", ".webp"))

    if is_image:
        await finalize_and_save_feedback(
            user=message.from_user,
            message_to_reply=message,
            state=state,
            bot=bot,
            photo_file_id=doc.file_id
        )
    else:
        lang = await get_user_language(message.from_user.id)
        invalid_doc = {
            "uz": "⚠️ Iltimos, faqat rasm yoki skrinshot faylini yuboring (PNG, JPG) yoki pastdagi tugma orqali rasmsiz davom eting:",
            "ru": "⚠️ Пожалуйста, отправьте только изображение (PNG, JPG) или продолжите без скриншота с помощью кнопки ниже:",
            "en": "⚠️ Please send an image or screenshot file (PNG, JPG) or proceed without screenshot using the button below:"
        }
        await message.answer(invalid_doc.get(lang, invalid_doc["uz"]), reply_markup=get_screenshot_step_keyboard(lang))


@router.message(FeedbackStates.uploading_screenshot, F.text)
async def process_text_during_screenshot(message: Message, state: FSMContext, bot: Bot):
    """If user types text instead of photo, proceed and finalize without photo gracefully."""
    if message.text.startswith("/"):
        await state.clear()
        return
    await finalize_and_save_feedback(
        user=message.from_user,
        message_to_reply=message,
        state=state,
        bot=bot,
        photo_file_id=None
    )


async def finalize_and_save_feedback(
    user,
    message_to_reply: Message,
    state: FSMContext,
    bot: Bot,
    photo_file_id: Optional[str] = None
):
    """Save record in database, notify player and dispatch alert to Head Admin (843508714)."""
    data = await state.get_data()
    report_type = data.get("report_type", "bug")
    category = data.get("category", "other")
    cat_title = data.get("category_title", category)
    description = data.get("description", "Tavsif ko'rsatilmagan")
    voice_file_id = data.get("voice_file_id")
    lang = await get_user_language(user.id)

    report_id = None
    async with AsyncSessionLocal() as session:
        db_user = await get_or_create_user(
            telegram_id=user.id,
            username=user.username,
            first_name=user.first_name
        )

        new_feedback = UserFeedback(
            user_id=db_user.id if db_user else None,
            telegram_id=user.id,
            report_type=report_type,
            category=category,
            description=description,
            screenshot_file_id=photo_file_id,
            voice_file_id=voice_file_id,
            device_info=f"Telegram client @{user.username or user.first_name}",
            status="pending",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        session.add(new_feedback)
        await session.commit()
        await session.refresh(new_feedback)
        report_id = new_feedback.id

        # Set internal media screenshot proxy url if photo is present
        if photo_file_id:
            new_feedback.screenshot_url = f"/system/bug-reports/{report_id}/media/screenshot"
            await session.commit()

    await state.clear()

    # Success confirmation customized per report type
    confirmations = {
        "suggestion": {
            "uz": (
                f"✅ <b>TAKLIFINGIZ QABUL QILINDI! (#{report_id})</b>\n\n"
                f"💡 <b>Turi:</b> Taklif & Yangi G'oya\n"
                f"📂 <b>Yo'nalish:</b> {cat_title}\n\n"
                f"Katta rahmat! Bosh administratorimiz va jamoamiz taklifingizni ko'rib chiqadi. "
                f"Agar g'oyangiz platformamizda joriy etilsa, sizga maxsus <b>Idea Bounty</b> mukofoti beriladi! 🎁"
            ),
            "ru": (
                f"✅ <b>ВАШЕ ПРЕДЛОЖЕНИЕ ПРИНЯТО! (#{report_id})</b>\n\n"
                f"💡 <b>Тип:</b> Идея / Предложение\n"
                f"📂 <b>Категория:</b> {cat_title}\n\n"
                f"Большое спасибо! Главный администратор изучит вашу идею. "
                f"В случае внедрения вам будет начислена награда <b>Idea Bounty</b>! 🎁"
            ),
            "en": (
                f"✅ <b>SUGGESTION SUBMITTED! (#{report_id})</b>\n\n"
                f"💡 <b>Type:</b> Suggestion & Idea\n"
                f"📂 <b>Area:</b> {cat_title}\n\n"
                f"Thank you! Our lead admin and team will review your idea. "
                f"If implemented, you will receive an <b>Idea Bounty</b> reward! 🎁"
            )
        },
        "complaint": {
            "uz": (
                f"✅ <b>SHIKOYATINGIZ QABUL QILINDI! (#{report_id})</b>\n\n"
                f"⚠️ <b>Turi:</b> Shikoyat & E'tiroz\n"
                f"📂 <b>Mavzu:</b> {cat_title}\n\n"
                f"Murojaatingiz Bosh administrator nazoratiga yuborildi. "
                f"Holat to'liq o'rganib chiqilib, tez orada sizga javob beriladi."
            ),
            "ru": (
                f"✅ <b>ВАША ЖАЛОБА ПРИНЯТА! (#{report_id})</b>\n\n"
                f"⚠️ <b>Тип:</b> Жалоба / Претензия\n"
                f"📂 <b>Тема:</b> {cat_title}\n\n"
                f"Ваше обращение передано Главному Администратору. "
                f"Ситуация будет изучена и вам будет дан ответ."
            ),
            "en": (
                f"✅ <b>COMPLAINT SUBMITTED! (#{report_id})</b>\n\n"
                f"⚠️ <b>Type:</b> Complaint & Issue\n"
                f"📂 <b>Topic:</b> {cat_title}\n\n"
                f"Your request has been forwarded to the Lead Admin. "
                f"It will be investigated thoroughly and answered soon."
            )
        },
        "bug": {
            "uz": (
                f"✅ <b>XATOLIK HISOBOTI QABUL QILINDI! (#{report_id})</b>\n\n"
                f"🛠️ <b>Turi:</b> Texnik Xatolik (Bug)\n"
                f"📂 <b>Bo'lim:</b> {cat_title}\n\n"
                f"Texnik jamoamiz xatolikni tez orada ko'rib chiqadi. "
                f"Agar bu haqiqiy dasturiy xato bo'lsa, hisobingizga <b>Bug Bounty</b> mukofoti taqdim etiladi! 🎁"
            ),
            "ru": (
                f"✅ <b>ОТЧЕТ ОБ ОШИБКЕ ПРИНЯТ! (#{report_id})</b>\n\n"
                f"🛠️ <b>Тип:</b> Техническая Ошибка (Баг)\n"
                f"📂 <b>Раздел:</b> {cat_title}\n\n"
                f"Техническая команда скоро изучит проблему. "
                f"Если это подтвержденный баг, вам поступит награда <b>Bug Bounty</b>! 🎁"
            ),
            "en": (
                f"✅ <b>BUG REPORT SUBMITTED! (#{report_id})</b>\n\n"
                f"🛠️ <b>Type:</b> Technical Bug\n"
                f"📂 <b>Section:</b> {cat_title}\n\n"
                f"Our tech team will review the issue shortly. "
                f"If confirmed, a <b>Bug Bounty</b> reward will be credited! 🎁"
            )
        }
    }

    user_confirm = confirmations.get(report_type, confirmations["bug"]).get(lang, confirmations["bug"]["uz"])
    main_kb = await async_get_main_keyboard(lang=lang, telegram_id=user.id)
    await message_to_reply.answer(user_confirm, reply_markup=main_kb, parse_mode="HTML")

    # Format admin alert header based on report type
    admin_headers = {
        "suggestion": f"💡 <b>YANGI TAKLIF / G'OYA! (#{report_id})</b>",
        "complaint": f"⚠️ <b>YANGI SHIKOYAT / E'TIROZ! (#{report_id})</b>",
        "bug": f"🚨 <b>YANGI TEXNIK XATOLIK! (#{report_id})</b>"
    }
    header_text = admin_headers.get(report_type, f"📨 <b>YANGI MUROJAAT! (#{report_id})</b>")
    user_display = f"@{user.username}" if user.username else f"ID: {user.id} ({html.escape(user.first_name or 'Oʻyinchi')})"

    admin_alert_caption = (
        f"{header_text}\n\n"
        f"👤 <b>Foydalanuvchi:</b> {user_display}\n"
        f"📂 <b>Yo'nalish:</b> {cat_title}\n"
        f"📝 <b>Matn:</b>\n<i>{html.escape(description[:500])}</i>\n\n"
        f"📸 <b>Skrinshot:</b> {'Mavjud' if photo_file_id else 'Biriktirilmagan'}\n"
        f"🎙️ <b>Ovozli xabar:</b> {'Mavjud' if voice_file_id else 'Yo‘q'}\n"
        f"⏳ <b>Holat:</b> Kutilmoqda (pending)"
    )

    # SMART ALERT ROUTING:
    # 1. Technical Bugs (bug) are critical for Lead DevOps/Tech Admin (843508714) -> Dispatched to Head Admin's Telegram DM.
    # 2. Suggestions (suggestion) & Complaints (complaint) are community/player issues.
    #    They are safely stored in DB and reviewed via Secret Room Web Hub (FeedbackSupportHub.svelte).
    #    If SUPPORT_CHAT_ID or explicit notification flag is configured, they route accordingly.
    target_chat_id = None
    if report_type == "bug":
        if getattr(settings, "NOTIFY_ADMIN_ON_BUGS", True):
            target_chat_id = getattr(settings, "SUPPORT_CHAT_ID", None) or HEAD_ADMIN_TELEGRAM_ID
    elif report_type == "suggestion":
        if getattr(settings, "SUPPORT_CHAT_ID", None):
            target_chat_id = settings.SUPPORT_CHAT_ID
        elif getattr(settings, "NOTIFY_ADMIN_ON_SUGGESTIONS", False):
            target_chat_id = HEAD_ADMIN_TELEGRAM_ID
    elif report_type == "complaint":
        if getattr(settings, "SUPPORT_CHAT_ID", None):
            target_chat_id = settings.SUPPORT_CHAT_ID
        elif getattr(settings, "NOTIFY_ADMIN_ON_COMPLAINTS", False):
            target_chat_id = HEAD_ADMIN_TELEGRAM_ID

    if not target_chat_id:
        logger.info(
            f"Feedback #{report_id} ({report_type}) queued in database for Secret Room Web Hub review. "
            f"Head Admin personal DM skipped to prevent notification overload."
        )
        return

    try:
        from app.bot.handlers.admin_feedback import get_admin_feedback_keyboard
        admin_kb = get_admin_feedback_keyboard(report_id, report_type=report_type, reward_granted=False, status="pending")

        if photo_file_id:
            await bot.send_photo(
                chat_id=target_chat_id,
                photo=photo_file_id,
                caption=admin_alert_caption,
                reply_markup=admin_kb,
                parse_mode="HTML"
            )
        else:
            await bot.send_message(
                chat_id=target_chat_id,
                text=admin_alert_caption,
                reply_markup=admin_kb,
                parse_mode="HTML"
            )

        # Forward voice note audio if present
        if voice_file_id:
            try:
                await bot.send_voice(
                    chat_id=target_chat_id,
                    voice=voice_file_id,
                    caption=f"🎙️ #{report_id} sonli murojaatning asl audio yozuvi"
                )
            except Exception as v_err:
                logger.warning(f"Could not forward voice to target chat {target_chat_id}: {v_err}")

        logger.info(f"Feedback #{report_id} ({report_type}) forwarded to chat ({target_chat_id}).")
    except Exception as notify_err:
        logger.warning(f"Could not forward feedback #{report_id} to chat ({target_chat_id}): {notify_err}")
