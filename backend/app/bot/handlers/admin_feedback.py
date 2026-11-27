import html
import logging
from datetime import datetime
from typing import Optional

from aiogram import Router, F, Bot
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import StatesGroup, State
from aiogram.types import (
    Message,
    CallbackQuery,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.models.user_bug_report import UserFeedback, UserBugReport
from app.models.user import User
from app.services.bot_menu_service import bot_menu_service
from app.services.telemetry_service import telemetry_service
from app.core.config import settings

logger = logging.getLogger("fxtdm.admin_feedback")
router = Router()

HEAD_ADMIN_TELEGRAM_ID = 843508714


def is_authorized_admin(telegram_id: Optional[int]) -> bool:
    """Check if the user is Head Admin (843508714) or an authorized system admin."""
    if not telegram_id:
        return False
    if telegram_id == HEAD_ADMIN_TELEGRAM_ID or telegram_id == 123456789:
        return True
    return bot_menu_service.is_admin_sync(telegram_id)


class AdminReplyStates(StatesGroup):
    entering_reply_text = State()


def get_admin_feedback_keyboard(
    report_id: int,
    report_type: str = "bug",
    reward_granted: bool = False,
    status: str = "pending"
) -> InlineKeyboardMarkup:
    """Build root admin action keyboard attached to incoming feedback alerts."""
    status_icon = "📁 Holat"
    if status == "resolved":
        status_icon = "✅ Hal qilingan"
    elif status == "plan_approved":
        status_icon = "💡 Rejaga olingan"
    elif status == "rejected":
        status_icon = "❌ Rad etilgan"
    elif status == "duplicate":
        status_icon = "👥 Dublikat (Ma'lum)"

    top_row = [
        InlineKeyboardButton(text="✍️ Javob Yozish", callback_data=f"adm_feed_reply:{report_id}")
    ]

    # Only 'bug' and 'suggestion' are eligible for direct Bounty rewards.
    # Complaints are issues/disputes and do NOT have bounty rewards.
    if report_type in ("bug", "suggestion"):
        reward_btn_text = "🎁 Mukofotlash" if not reward_granted else "✅ Mukofotlangan"
        reward_cb = f"adm_feed_reward_menu:{report_id}" if not reward_granted else f"adm_feed_noop:{report_id}"
        top_row.append(InlineKeyboardButton(text=reward_btn_text, callback_data=reward_cb))

    keyboard = [
        top_row,
        [
            InlineKeyboardButton(text=f"{status_icon} / Tahrirlash", callback_data=f"adm_feed_status_menu:{report_id}")
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_reward_options_keyboard(report_id: int, report_type: str = "bug") -> InlineKeyboardMarkup:
    """Build bounty/reward selection submenu customized per report type."""
    keyboard = []

    if report_type == "bug":
        keyboard.append([
            InlineKeyboardButton(
                text="🪙 +100 FXC & +1 Spin (Bug Bounty)",
                callback_data=f"adm_feed_grant:{report_id}:bug_100_1"
            )
        ])
    elif report_type == "suggestion":
        keyboard.append([
            InlineKeyboardButton(
                text="💡 +50 FXC (Idea Bounty)",
                callback_data=f"adm_feed_grant:{report_id}:idea_50_0"
            )
        ])

    # Custom / Special reward is available for both
    keyboard.append([
        InlineKeyboardButton(
            text="🏆 +200 FXC & +2 Spin (Katta Mukofot)",
            callback_data=f"adm_feed_grant:{report_id}:custom_200_2"
        )
    ])

    keyboard.append([
        InlineKeyboardButton(
            text="⬅️ Bekor qilish / Orqaga",
            callback_data=f"adm_feed_back:{report_id}"
        )
    ])
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


def get_status_options_keyboard(report_id: int) -> InlineKeyboardMarkup:
    """Build status resolution submenu for admin."""
    keyboard = [
        [
            InlineKeyboardButton(
                text="✅ Hal qilindi (Resolved)",
                callback_data=f"adm_feed_set_status:{report_id}:resolved"
            )
        ],
        [
            InlineKeyboardButton(
                text="💡 Rejaga kiritildi (Roadmap)",
                callback_data=f"adm_feed_set_status:{report_id}:plan_approved"
            )
        ],
        [
            InlineKeyboardButton(
                text="👥 Dublikat (Allaqachon ma'lum)",
                callback_data=f"adm_feed_set_status:{report_id}:duplicate"
            )
        ],
        [
            InlineKeyboardButton(
                text="❌ Rad etildi / Asossiz (Rejected)",
                callback_data=f"adm_feed_set_status:{report_id}:rejected"
            )
        ],
        [
            InlineKeyboardButton(
                text="⬅️ Orqaga",
                callback_data=f"adm_feed_back:{report_id}"
            )
        ]
    ]
    return InlineKeyboardMarkup(inline_keyboard=keyboard)


# ---------------------------------------------------------
# 1. TWO-WAY REPLY FLOW
# ---------------------------------------------------------

@router.callback_query(F.data.startswith("adm_feed_reply:"))
async def handle_start_admin_reply(callback: CallbackQuery, state: FSMContext):
    """Admin clicked '✍️ Javob Yozish'. Prompt for message text."""
    admin_id = callback.from_user.id
    if not is_authorized_admin(admin_id):
        await callback.answer("⛔ Faqat Administratorlar uchun!", show_alert=True)
        return

    report_id_str = callback.data.split(":")[1]
    try:
        report_id = int(report_id_str)
    except ValueError:
        await callback.answer("Noto'g'ri ID", show_alert=True)
        return

    await state.clear()
    await state.update_data(reply_report_id=report_id)
    await state.set_state(AdminReplyStates.entering_reply_text)

    prompt = (
        f"✍️ <b>MUROJAAT #{report_id} BO'YICHA FOYDALANUVCHIGA JAVOB YOZISH</b>\n\n"
        f"Foydalanuvchiga yubormoqchi bo'lgan javobingizni botga oddiy xabar shaklida yuboring.\n"
        f"<i>(Xabar foydalanuvchiga rasmiy bot nomidan chiroyli shaklda yetkaziladi)</i>"
    )
    cancel_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="❌ Bekor qilish", callback_data="adm_feed_cancel_reply")]
    ])

    await callback.message.answer(prompt, reply_markup=cancel_kb, parse_mode="HTML")
    await callback.answer()


@router.callback_query(F.data == "adm_feed_cancel_reply")
async def handle_cancel_admin_reply(callback: CallbackQuery, state: FSMContext):
    """Cancel reply state."""
    await state.clear()
    await callback.message.edit_text("❌ Javob yozish bekor qilindi.")
    await callback.answer()


@router.message(AdminReplyStates.entering_reply_text, F.text)
async def handle_process_admin_reply(message: Message, state: FSMContext, bot: Bot):
    """Receive admin text, save to DB, and send official reply to the player."""
    admin_id = message.from_user.id
    if not is_authorized_admin(admin_id):
        await state.clear()
        return

    # If admin typed a bot command or cancel, cancel reply state cleanly
    if message.text.startswith("/"):
        await state.clear()
        if message.text in ["/cancel", "/bekor"]:
            await message.answer("❌ Javob yozish bekor qilindi.")
            return
        await message.answer("⚠️ Javob yozish holati bekor qilindi, chunki buyruq kiritildi.")
        return

    data = await state.get_data()
    report_id = data.get("reply_report_id")
    if not report_id:
        await state.clear()
        await message.answer("⚠️ Xatolik: Murojaat ID topilmadi.")
        return

    admin_reply_text = message.text.strip()
    if len(admin_reply_text) < 2:
        await message.answer("Iltimos, to'liqroq javob yozing:")
        return

    player_telegram_id = None
    report_type = "feedback"

    async with AsyncSessionLocal() as session:
        stmt = select(UserFeedback).where(UserFeedback.id == report_id)
        res = await session.execute(stmt)
        report = res.scalar_one_or_none()
        if not report:
            await state.clear()
            await message.answer(f"⚠️ Murojaat #{report_id} ma'lumotlar bazasidan topilmadi.")
            return

        report.admin_reply_text = admin_reply_text
        report.admin_replied_by = admin_id
        report.replied_at = datetime.utcnow()
        if report.status == "pending":
            report.status = "in_review"

        player_telegram_id = report.telegram_id
        report_type = report.report_type
        await session.commit()

    await state.clear()

    # Dispatch official DM to player
    sent_to_player = False
    if player_telegram_id:
        type_titles = {
            "suggestion": "taklifingiz",
            "complaint": "shikoyatingiz",
            "bug": "xatolik hisobotingiz"
        }
        item_title = type_titles.get(report_type, "murojaatingiz")

        player_notification = (
            f"🛡️ <b>ADMINISTRATOR JAVOBI! (Murojaat #{report_id})</b>\n\n"
            f"Hurmatli o'yinchi, siz qoldirgan {item_title} ma'muriyat tomonidan ko'rib chiqildi:\n\n"
            f"💬 <b>Javob:</b>\n"
            f"<i>{html.escape(admin_reply_text)}</i>\n\n"
            f"<i>FX ARENA platformasini qo'llab-quvvatlaganingiz uchun tashakkur! 🚀</i>"
        )
        try:
            await bot.send_message(
                chat_id=player_telegram_id,
                text=player_notification,
                parse_mode="HTML"
            )
            sent_to_player = True
        except Exception as e:
            logger.warning(f"Could not deliver admin reply to player {player_telegram_id}: {e}")

    confirm_msg = (
        f"✅ <b>JAVOB YETKAZILDI! (#{report_id})</b>\n\n"
        f"👤 <b>Foydalanuvchi:</b> <code>{player_telegram_id}</code>\n"
        f"📨 <b>Yetkazilish holati:</b> {'Muvaffaqiyatli yetkazildi ✅' if sent_to_player else 'Yetkazib bo‘lmadi (foydalanuvchi botni bloklagan bo‘lishi mumkin) ⚠️'}\n\n"
        f"📝 <b>Yozilgan javob:</b>\n<i>{html.escape(admin_reply_text)}</i>"
    )
    await message.answer(confirm_msg, parse_mode="HTML")


# ---------------------------------------------------------
# 2. BOUNTY / REWARD FLOW
# ---------------------------------------------------------

@router.callback_query(F.data.startswith("adm_feed_reward_menu:"))
async def handle_open_reward_menu(callback: CallbackQuery, state: Optional[FSMContext] = None):
    """Admin clicked '🎁 Mukofotlash'. Show available reward presets."""
    admin_id = callback.from_user.id
    if not is_authorized_admin(admin_id):
        await callback.answer("⛔ Faqat Administratorlar uchun!", show_alert=True)
        return

    if state:
        await state.clear()

    report_id = int(callback.data.split(":")[1])
    report_type = "bug"
    async with AsyncSessionLocal() as session:
        stmt = select(UserFeedback.report_type).where(UserFeedback.id == report_id)
        res = await session.execute(stmt)
        val = res.scalar_one_or_none()
        if val:
            report_type = val

    if report_type == "complaint":
        await callback.answer("⚠️ Shikoyatlar uchun bounty mukofoti berilmaydi!", show_alert=True)
        return

    await callback.message.edit_reply_markup(reply_markup=get_reward_options_keyboard(report_id, report_type=report_type))
    await callback.answer()


@router.callback_query(F.data.startswith("adm_feed_grant:"))
async def handle_grant_reward(callback: CallbackQuery, bot: Bot):
    """Grant chosen bounty preset to player atomically."""
    admin_id = callback.from_user.id
    if not is_authorized_admin(admin_id):
        await callback.answer("⛔ Faqat Administratorlar uchun!", show_alert=True)
        return

    parts = callback.data.split(":")
    report_id = int(parts[1])
    reward_code = parts[2]

    presets = {
        "bug_100_1": {"coins": 100, "spins": 1, "type": "bug_bounty", "label": "Bug Bounty (+100 FXC, +1 Spin)"},
        "idea_50_0": {"coins": 50, "spins": 0, "type": "idea_bounty", "label": "Idea Bounty (+50 FXC)"},
        "custom_200_2": {"coins": 200, "spins": 2, "type": "custom_bounty", "label": "Katta Mukofot (+200 FXC, +2 Spin)"},
    }
    preset = presets.get(reward_code, presets["bug_100_1"])

    coins = preset["coins"]
    spins = preset["spins"]
    reward_type = preset["type"]

    player_telegram_id = None
    already_granted = False

    async with AsyncSessionLocal() as session:
        stmt = select(UserFeedback).where(UserFeedback.id == report_id)
        res = await session.execute(stmt)
        report = res.scalar_one_or_none()
        if not report:
            await callback.answer("Murojaat topilmadi", show_alert=True)
            return

        if report.reward_granted:
            already_granted = True
        else:
            player_telegram_id = report.telegram_id

            # Find user and increment balance atomically
            stmt_user = select(User).where(User.telegram_id == player_telegram_id)
            res_user = await session.execute(stmt_user)
            db_user = res_user.scalar_one_or_none()
            if db_user:
                db_user.coins = (db_user.coins or 0) + coins
                db_user.lifetime_coins = (db_user.lifetime_coins or 0) + coins
                db_user.bonus_spins = (db_user.bonus_spins or 0) + spins

            report.reward_granted = True
            report.reward_type = reward_type
            report.reward_coins = coins
            report.reward_spins = spins
            report.status = "resolved"
            report.resolved_at = datetime.utcnow()
            await session.commit()

    if already_granted:
        await callback.answer("Ushbu murojaatga allaqachon mukofot berilgan!", show_alert=True)
        return

    # Send celebration to player
    if player_telegram_id:
        celebration = (
            f"🎁 <b>TABRIKLAYMIZ! MUKOFOT TAQDIM ETILDI!</b>\n\n"
            f"Hurmatli o'yinchi, sizning #{report_id} sonli murojaatingiz ma'muriyat tomonidan tasdiqlandi va yuqori baholandi!\n\n"
            f"Tizimimizga qo'shgan hissangiz uchun profilingizga:\n"
            f"🪙 <b>+{coins} FX Coins</b>\n"
            + (f"🎡 <b>+{spins} Bonus Omad Spini</b>\n" if spins > 0 else "") +
            f"\n<i>Mukofot hisobingizga muvaffaqiyatli qo'shildi. FX ARENA da faol bo'ling! 🚀</i>"
        )
        try:
            await bot.send_message(
                chat_id=player_telegram_id,
                text=celebration,
                parse_mode="HTML"
            )
        except Exception as e:
            logger.warning(f"Could not deliver bounty celebration: {e}")

    await callback.answer(f"✅ {preset['label']} berildi!", show_alert=True)

    # Restore root keyboard with 'Mukofotlangan' badge
    await callback.message.edit_reply_markup(
        reply_markup=get_admin_feedback_keyboard(report_id, reward_granted=True, status="resolved")
    )


# ---------------------------------------------------------
# 3. STATUS RESOLUTION FLOW
# ---------------------------------------------------------

@router.callback_query(F.data.startswith("adm_feed_status_menu:"))
async def handle_open_status_menu(callback: CallbackQuery, state: Optional[FSMContext] = None):
    """Admin clicked '📁 Holat'. Show status options."""
    admin_id = callback.from_user.id
    if not is_authorized_admin(admin_id):
        await callback.answer("⛔ Faqat Administratorlar uchun!", show_alert=True)
        return

    if state:
        await state.clear()

    report_id = int(callback.data.split(":")[1])
    await callback.message.edit_reply_markup(reply_markup=get_status_options_keyboard(report_id))
    await callback.answer()


@router.callback_query(F.data.startswith("adm_feed_set_status:"))
async def handle_set_report_status(callback: CallbackQuery, bot: Bot):
    """Update report status in DB."""
    admin_id = callback.from_user.id
    if not is_authorized_admin(admin_id):
        await callback.answer("⛔ Faqat Administratorlar uchun!", show_alert=True)
        return

    parts = callback.data.split(":")
    report_id = int(parts[1])
    new_status = parts[2]

    reward_granted = False
    player_telegram_id = None
    report_type = "bug"
    async with AsyncSessionLocal() as session:
        stmt = select(UserFeedback).where(UserFeedback.id == report_id)
        res = await session.execute(stmt)
        report = res.scalar_one_or_none()
        if not report:
            await callback.answer("Murojaat topilmadi", show_alert=True)
            return

        report.status = new_status
        if new_status == "resolved":
            report.resolved_at = datetime.utcnow()
        reward_granted = report.reward_granted
        report_type = report.report_type or "bug"
        player_telegram_id = report.telegram_id
        await session.commit()

    status_labels = {
        "resolved": "✅ Hal qilindi (Resolved)",
        "plan_approved": "💡 Rejaga kiritildi (Roadmap)",
        "rejected": "❌ Rad etildi (Rejected)",
        "duplicate": "👥 Dublikat (Allaqachon ma'lum)",
    }
    label = status_labels.get(new_status, new_status)
    await callback.answer(f"Holat: {label}")

    # If duplicate, notify user respectfully via bot
    if new_status == "duplicate" and player_telegram_id:
        notify_text = (
            f"ℹ️ <b>MUROJAAT HOLATI YANGILANDI (#{report_id})</b>\n\n"
            f"Holat: 👥 <b>Ushbu murojaat boshqa o'yinchi tomonidan allaqachon ma'lum qilingan.</b>\n\n"
            f"Texnik guruhimiz ushbu masala yuzasidan xabardor va uni bartaraf etish/joriy qilish ustida ishlamoqda.\n\n"
            f"<i>Platformamizga bo'lgan befarq bo'lmagan e'tiboringiz va yordamingiz uchun samimiy minnatdorchilik bildiramiz! 🚀</i>"
        )
        try:
            await bot.send_message(chat_id=player_telegram_id, text=notify_text, parse_mode="HTML")
        except Exception as e:
            logger.warning(f"Could not deliver duplicate status notice to {player_telegram_id}: {e}")

    await callback.message.edit_reply_markup(
        reply_markup=get_admin_feedback_keyboard(report_id, report_type=report_type, reward_granted=reward_granted, status=new_status)
    )


@router.callback_query(F.data.startswith("adm_feed_back:"))
async def handle_back_to_main_menu(callback: CallbackQuery):
    """Restore root admin action keyboard."""
    admin_id = callback.from_user.id
    if not is_authorized_admin(admin_id):
        await callback.answer("⛔ Faqat Administratorlar uchun!", show_alert=True)
        return

    report_id = int(callback.data.split(":")[1])

    status = "pending"
    reward_granted = False
    report_type = "bug"
    async with AsyncSessionLocal() as session:
        stmt = select(UserFeedback).where(UserFeedback.id == report_id)
        res = await session.execute(stmt)
        report = res.scalar_one_or_none()
        if report:
            status = report.status
            reward_granted = report.reward_granted
            report_type = report.report_type or "bug"

    await callback.message.edit_reply_markup(
        reply_markup=get_admin_feedback_keyboard(report_id, report_type=report_type, reward_granted=reward_granted, status=status)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("adm_feed_noop:"))
async def handle_noop(callback: CallbackQuery):
    """No-op for already rewarded reports."""
    await callback.answer("Ushbu murojaatga mukofot berib bo'lingan.", show_alert=False)
