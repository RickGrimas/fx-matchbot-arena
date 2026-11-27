import logging
from aiogram import Router, F
from aiogram.filters import Command
from aiogram.types import Message, CallbackQuery, InlineKeyboardMarkup, InlineKeyboardButton
from sqlalchemy import select

from app.db.session import AsyncSessionLocal
from app.models.admin_user import AdminUser
from app.models.user import User
from app.services.ai.deepseek_superadmin_service import deepseek_superadmin_service

logger = logging.getLogger(__name__)

router = Router()


async def is_super_admin(telegram_id: int) -> bool:
    """Check if telegram_id belongs to an active Super Admin (including hardcoded Root Owner)."""
    if telegram_id in (843508714, 123456789):
        return True
    async with AsyncSessionLocal() as session:
        stmt = select(AdminUser).where(
            AdminUser.telegram_id == telegram_id,
            AdminUser.role == "super_admin",
            AdminUser.is_active == True
        )
        res = await session.execute(stmt)
        return res.scalar_one_or_none() is not None


async def superadmin_ai_filter(message: Message) -> bool:
    """Strict filter so Superadmin AI only triggers on explicit admin inquiries and NEVER intercepts menu buttons."""
    if not message.text:
        return False
    text = message.text.strip()
    
    # Never intercept commands or back buttons
    if text.startswith("/"):
        return False
        
    from app.bot.keyboards import is_back_button
    if is_back_button(text):
        return False
        
    # Never intercept standard or custom menu actions
    from app.services.bot_menu_service import bot_menu_service
    action, _ = bot_menu_service.match_action(text)
    if action is not None:
        return False
        
    # User must be an authentic Super Admin
    if not await is_super_admin(message.from_user.id):
        return False
        
    # Must match admin operational triggers or explicit ! prefix
    admin_triggers = [
        "statistika", "stats", "telemetriya", "iqtisod", "tanga", "coin",
        "ban", "blok", "spin", "qidir", "kim", "o'yinchi", "user",
        "to'xtat", "turnir", "baraban", "kartalar"
    ]
    return any(trig in text.lower() for trig in admin_triggers) or text.startswith("!")


@router.message(Command("admin_ai"))
async def cmd_superadmin_ai(message: Message):
    """Super Admin AI assistant command."""
    if not await is_super_admin(message.from_user.id):
        return  # Silently ignore for non-superadmins

    await message.answer(
        "🛡️ <b>FX ARENA Super Admin AI Yordamchisi:</b>\n\n"
        "Men platforma boshqaruvi bo'yicha buyruqlaringizni qabul qilishga tayyorman.\n"
        "Masalan:\n"
        "• <i>'Umumiy statistika va foydalanuvchilar sonini ko'rsat'</i>\n"
        "• <i>'ghostman02 nikli o'yinchini qidir'</i>\n"
        "• <i>'PUBG ID 512345678 ga +5000 tanga qo'sh'</i>\n"
        "• <i>'PUBG ID 512345678 ga 3 ta bonus spin ber'</i>\n"
        "• <i>'PUBG ID 512345678 ga firibgarlik uchun ban ber'</i>\n\n"
        "Savol yoki buyrug'ingizni yozing:",
        parse_mode="HTML"
    )


@router.message(superadmin_ai_filter)
async def handle_superadmin_ai_message(message: Message):
    """Process natural language commands if sent by Super Admin."""
    text = message.text.strip()

    # Indicate typing
    try:
        await message.bot.send_chat_action(chat_id=message.chat.id, action="typing")
    except Exception:
        pass

    response_text, pending_action = await deepseek_superadmin_service.chat(text)

    reply_markup = None
    if pending_action:
        act_type = pending_action["action_type"]
        uid = pending_action["user_id"]
        param = pending_action.get("delta", 0)

        # Build inline confirmation buttons
        reply_markup = InlineKeyboardMarkup(inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="✅ Bajarilsin (Tasdiqlash)",
                    callback_data=f"ai_act:{act_type}:{uid}:{param}"
                ),
                InlineKeyboardButton(
                    text="❌ Bekor qilish",
                    callback_data="ai_act:cancel:0:0"
                )
            ]
        ])

    try:
        await message.answer(response_text, reply_markup=reply_markup, parse_mode="HTML")
    except Exception:
        await message.answer(response_text, reply_markup=reply_markup)


@router.callback_query(F.data.startswith("ai_act:"))
async def handle_ai_action_callback(callback: CallbackQuery):
    """Process inline confirmation buttons for state-changing AI actions."""
    if not await is_super_admin(callback.from_user.id):
        await callback.answer("Ruxsat berilmagan!", show_alert=True)
        return

    parts = callback.data.split(":")
    if len(parts) < 4:
        await callback.answer("Noto'g'ri so'rov formati")
        return

    _, action, user_id_str, param_str = parts

    if action == "cancel":
        await callback.message.edit_text("❌ <b>Amal bekor qilindi. Hech qanday o'zgarish kiritilmadi.</b>", parse_mode="HTML")
        await callback.answer("Bekor qilindi")
        return

    user_id = int(user_id_str)

    async with AsyncSessionLocal() as session:
        user = await session.get(User, user_id)
        if not user:
            await callback.answer("O'yinchi topilmadi!", show_alert=True)
            return

        if action == "ban":
            user.is_banned = True
            await session.commit()
            result_msg = (
                f"✅ <b>Amal bajarildi!</b>\n\n"
                f"🚫 <b>{user.in_game_name or user.pubg_id}</b> tizimdan bloklandi (Banned).\n"
                f"Super Admin tasdig'i asosida kuchga kirdi."
            )

        elif action in ["adjust_coins", "adjust_elo"]:
            delta = int(float(param_str))
            old_coins = user.coins or 0
            user.coins = max(0, old_coins + delta)
            await session.commit()
            result_msg = (
                f"✅ <b>Amal bajarildi!</b>\n\n"
                f"🪙 <b>{user.in_game_name or user.pubg_id}</b> tanga balansi yangilandi:\n"
                f"Balans: {old_coins:,} ➔ <b>{user.coins:,} FXC</b> ({'+' if delta > 0 else ''}{delta:,})"
            )

        elif action == "add_spins":
            spins = int(float(param_str))
            old_spins = user.bonus_spins or 0
            user.bonus_spins = max(0, old_spins + spins)
            await session.commit()
            result_msg = (
                f"✅ <b>Amal bajarildi!</b>\n\n"
                f"🎁 <b>{user.in_game_name or user.pubg_id}</b> bonus spinlari yangilandi:\n"
                f"Spinlar: {old_spins} ➔ <b>{user.bonus_spins} ta</b> (+{spins})"
            )
        else:
            result_msg = "⚠️ Noma'lum amal"

        await callback.message.edit_text(result_msg, parse_mode="HTML")
        await callback.answer("Muvaffaqiyatli bajarildi!")
