import io
import base64
import logging
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from sqlalchemy import select, or_

from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.models.match import Match
from app.services.matchmaking_service import matchmaking_service
from app.services.bot_menu_service import bot_menu_service
from app.bot.utils import get_user_language

logger = logging.getLogger(__name__)

router = Router()


@router.message(Command("match"))
async def handle_match_info(message: Message):
    """Check current active match info, opponent details, Anti-Cheat code, and countdown timer."""
    async with AsyncSessionLocal() as session:
        res_u = await session.execute(select(User).where(User.telegram_id == message.from_user.id))
        user = res_u.scalar_one_or_none()
        if not user:
            await message.answer("Siz hali ro'yxatdan o'tmagansiz. /start tugmasini bosing.")
            return

        stmt = select(Match).where(
            or_(Match.host_id == user.id, Match.guest_id == user.id),
            Match.status.in_(["lobby", "in_progress", "verifying"])
        ).order_by(Match.id.desc())
        res_m = await session.execute(stmt)
        active_match = res_m.scalar_one_or_none()

    play_url = bot_menu_service.get_play_url()
    arena_url = f"{play_url}#duel"

    if not active_match:
        inline_kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⚔️ 1v1 Arenaga Kirish (Play)", web_app=WebAppInfo(url=arena_url))],
            [InlineKeyboardButton(text="🤖 AI Murabbiy", callback_data="open_ai_coach")]
        ])
        await message.answer(
            "ℹ️ **Sizda ayni paytda faol 1v1 match yo'q.**\n\n"
            "Yangi raqib qidirish yoki xona ochish uchun pastdagi **⚔️ 1v1 Arenaga Kirish** tugmasini bosing!",
            reply_markup=inline_kb,
            parse_mode="Markdown"
        )
        return

    detail = await matchmaking_service.get_match_detail(active_match.id, message.from_user.id)
    if not detail:
        await message.answer("O'yin ma'lumotlarini yuklashda xatolik yuz berdi.")
        return

    opponent = detail.guest if detail.your_role == "host" else detail.host
    opp_name = opponent.in_game_name if opponent else "Kutilmoqda..."
    opp_id = opponent.pubg_id if opponent else "?"
    opp_elo = round(float(opponent.elo_rating or 0.0), 1) if opponent else 0.0

    rem_mins = (detail.remaining_seconds or 0) // 60
    rem_secs = (detail.remaining_seconds or 0) % 60

    role_badge = "👑 HOST (Xona ochuvchi)" if detail.your_role == "host" else "👥 GUEST (Mehmon)"

    text = (
        f"🎮 **FAOL 1v1 TDM MATCH #{detail.id}**\n\n"
        f"📌 **Holat:** `{detail.status.upper()}`\n"
        f"🎖️ **Sizning rolingiz:** {role_badge}\n"
        f"👤 **Raqibingiz:** {opp_name} (PUBG ID: `{opp_id}`, ELO: {opp_elo})\n"
        f"🏠 **Xona (Room ID):** `{detail.room_code or 'Host hali kiritmadi'}`\n"
        f"⏳ **Qolgan vaqt:** {rem_mins} daqiqa {rem_secs} soniya\n\n"
        f"📸 **O'yin yakunlangach, natija skrinshotini to'g'ridan-to'g'ri ushbu botga rasm holida yuboring!**"
    )
    inline_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⚔️ Arenaga Kirish (Live)", web_app=WebAppInfo(url=arena_url))]
    ])
    await message.answer(text, reply_markup=inline_kb, parse_mode="Markdown")


@router.message(F.photo)
async def handle_photo_input(message: Message):
    """
    Directly handles photos sent to the bot:
    1. If user is in an active match: processes match result screenshot with OpenAI Vision & Anti-Cheat OCR.
    2. If user is not in an active match: guides user to Mini App tasks or AI Coach.
    """
    async with AsyncSessionLocal() as session:
        res_u = await session.execute(select(User).where(User.telegram_id == message.from_user.id))
        user = res_u.scalar_one_or_none()
        if not user:
            return

        stmt = select(Match).where(
            or_(Match.host_id == user.id, Match.guest_id == user.id),
            Match.status.in_(["lobby", "in_progress", "verifying"])
        ).order_by(Match.id.desc())
        res_m = await session.execute(stmt)
        active_match = res_m.scalar_one_or_none()

    play_url = bot_menu_service.get_play_url()
    arena_url = f"{play_url}#duel"

    # CASE A: No active match -> Guide user
    if not active_match:
        lang = await get_user_language(message.from_user.id)
        messages = {
            "uz": (
                "📸 **Skrinshot qabul qilindi!**\n\n"
                "• **1v1 Arena Natijasi:** Hozir sizda faol o'yin yo'q. Yangi duel boshlash uchun **⚔️ 1v1 Arena** tugmasini bosing.\n"
                "• **Topshiriq / Obuna Skrinshoti:** Ijtimoiy tarmoq obuna skrinshotlarini bevosita **Mini App > Topshiriqlar** bo'limida yuklang.\n"
                "• **AI Murabbiy:** PUBG sozlamalari bo'yicha maslahat olish uchun **🤖 AI Murabbiy** bo'limiga kiring."
            ),
            "ru": (
                "📸 **Скриншот принят!**\n\n"
                "• **Результат 1v1 Арены:** У вас нет активного матча. Нажмите **⚔️ 1v1 Арена**, чтобы начать.\n"
                "• **Скриншот задания:** Загружайте подписки в **Mini App > Задания**.\n"
                "• **AI Тренер:** Для разбора настроек перейдите в **🤖 AI Тренер**."
            ),
            "en": (
                "📸 **Screenshot received!**\n\n"
                "• **1v1 Arena Result:** You have no active match. Press **⚔️ 1v1 Arena** to queue.\n"
                "• **Task Verification:** Submit social tasks in **Mini App > Tasks**.\n"
                "• **AI Coach:** To review gameplay or settings, open **🤖 AI Coach**."
            )
        }
        inline_kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⚔️ 1v1 Arena (Play)", web_app=WebAppInfo(url=arena_url))],
            [InlineKeyboardButton(text="🎮 FX Mini App", web_app=WebAppInfo(url=play_url))],
            [InlineKeyboardButton(text="🤖 AI Murabbiy", callback_data="open_ai_coach")]
        ])
        await message.answer(messages.get(lang, messages["uz"]), reply_markup=inline_kb, parse_mode="Markdown")
        return

    # CASE B: User is in an ACTIVE MATCH -> Process result via Anti-Cheat Vision
    waiting_msg = await message.answer(
        f"🔍 **Match #{active_match.id} skrinshoti qabul qilindi!**\n\n"
        f"AI Vision orqali o'yinchi niklari, UTC vaqt tamg'asi "
        f"va kill hisoblari tahlil qilinmoqda, iltimos kuting...",
        parse_mode="Markdown"
    )

    try:
        photo = message.photo[-1]
        file_io = io.BytesIO()
        await message.bot.download(photo.file_id, destination=file_io)
        file_bytes = file_io.getvalue()
        b64_img = f"data:image/jpeg;base64,{base64.b64encode(file_bytes).decode('utf-8')}"

        result = await matchmaking_service.process_screenshot_submission(
            match_id=active_match.id,
            telegram_id=message.from_user.id,
            image_base64=b64_img
        )

        if not result.get("success"):
            await waiting_msg.edit_text(
                f"❌ **Skrinshot qabul qilinmadi!**\n\n"
                f"Sabab: {result.get('reason', 'Noma`lum xatolik')}\n\n"
                f"Iltimos, PUBG Mobile Warehouse TDM yakuniy statistika jadvali va UTC vaqti "
                f"aniq ko'ringan toza skrinshotni qayta yuboring.",
                parse_mode="Markdown"
            )
            return

        decision = result.get("decision")
        if decision == "verified":
            await waiting_msg.edit_text(
                f"✅ **NATIJA MUVAFFAQIYATLI TASDIQLANDI!** (Match #{active_match.id})\n\n"
                f"🏆 **G'olib:** {result.get('winner')}\n"
                f"📊 **Hisob:** {result.get('score')}\n\n"
                f"G'olib va mag'lubning ELO reyting ballari bazada yangilandi!",
                parse_mode="Markdown"
            )
        else:
            await waiting_msg.edit_text(
                f"⏳ **Skrinshot qabul qilindi!** (Match #{active_match.id})\n\n"
                f"Raqibingizga natijani tasdiqlash yoki o'z skrinshotini yuklash bo'yicha bildirishnoma yuborildi.\n"
                f"15 daqiqalik taymer tugashi bilan o'yin avtomatik yakunlanadi.",
                parse_mode="Markdown"
            )

    except Exception as e:
        logger.exception(f"Error handling active match screenshot in bot: {e}")
        await waiting_msg.edit_text(f"⚠️ Skrinshotni tahlil qilishda xatolik yuz berdi: {str(e)}")


@router.callback_query(F.data == "open_ai_coach")
async def handle_callback_ai_coach(callback: CallbackQuery, state: FSMContext):
    """Launch AI coach session from inline buttons."""
    from app.bot.handlers.ai_assistant import start_ai_session
    await callback.answer()
    await start_ai_session(callback.message, state)


@router.callback_query(F.data.startswith("match_detail_"))
async def handle_callback_match_detail(callback: CallbackQuery):
    """Show details of active match on button click."""
    match_id = int(callback.data.split("_")[-1])
    detail = await matchmaking_service.get_match_detail(match_id, callback.from_user.id)
    if not detail:
        await callback.answer("Match topilmadi.", show_alert=True)
        return

    rem_mins = (detail.remaining_seconds or 0) // 60
    rem_secs = (detail.remaining_seconds or 0) % 60
    await callback.message.answer(
        f"🎮 **Match #{detail.id} Ma'lumotlari:**\n\n"
        f"📌 Holat: `{detail.status.upper()}`\n"
        f"🏠 Xona: `{detail.room_code or 'Kutilmoqda...'}`\n"
        f"⏳ Qolgan vaqt: {rem_mins}m {rem_secs}s",
        parse_mode="Markdown"
    )
    await callback.answer()
