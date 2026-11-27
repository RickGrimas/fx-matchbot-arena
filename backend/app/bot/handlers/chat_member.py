import logging
import asyncio
from aiogram import Router, Bot
from aiogram.types import ChatMemberUpdated, MenuButtonCommands, MenuButtonWebApp, WebAppInfo, ReplyKeyboardRemove
from app.services.mandatory_subscription_service import mandatory_sub_service, extract_clean_chat_id
from app.services.bot_menu_service import bot_menu_service
from app.bot.utils import get_user_language

logger = logging.getLogger("fxtdm.bot.chat_member")
router = Router()


@router.chat_member()
async def handle_channel_member_updated(event: ChatMemberUpdated, bot: Bot):
    """
    Real-time detection of user joining or leaving any mandatory channel.
    If a player leaves or is kicked from the channel:
    - Instantly invalidate in-memory positive cache.
    - Revoke native Telegram Mini App Menu Button (switch to MenuButtonCommands).
    - Remove reply keyboard and send subscription warning card.
    """
    if not mandatory_sub_service.is_enabled:
        return

    user = event.new_chat_member.user
    if not user or user.is_bot:
        return

    telegram_id = user.id

    # Super admins are exempt from revocation
    if mandatory_sub_service.is_super_admin_sync(telegram_id) or await mandatory_sub_service.is_super_admin(telegram_id):
        return

    active_channels = mandatory_sub_service.get_active_channels()
    if not active_channels:
        return

    event_chat_id = str(event.chat.id)
    event_chat_username = f"@{event.chat.username}" if event.chat.username else ""

    # Verify if event belongs to one of the configured mandatory channels
    is_target_channel = False
    for ch in active_channels:
        if ch.get("channel_type") != "telegram":
            continue
        c_id = str(ch.get("chat_id") or "")
        c_url = str(ch.get("url") or "")
        if c_id and (c_id == event_chat_id or (event_chat_username and c_id.lower() == event_chat_username.lower())):
            is_target_channel = True
            break
        if c_url and event_chat_username and event_chat_username.lower() in c_url.lower():
            is_target_channel = True
            break

    if not is_target_channel:
        return

    new_status = event.new_chat_member.status
    old_status = event.old_chat_member.status

    # 1. USER LEFT OR WAS KICKED/BANNED FROM MANDATORY CHANNEL
    if new_status in ("left", "kicked", "banned"):
        logger.info(
            f"🚫 Real-time alert: User {telegram_id} (@{user.username}) LEFT channel {event.chat.id} ({event.chat.title}). "
            f"Revoking bot and Mini App access..."
        )
        # Invalidate positive verification cache immediately
        mandatory_sub_service.invalidate_user_cache(telegram_id)

        # 1.1 Immediately reset Telegram chat menu button to standard commands
        try:
            await bot.set_chat_menu_button(
                chat_id=telegram_id,
                menu_button=MenuButtonCommands()
            )
        except Exception as e:
            logger.debug(f"Could not reset menu button for user {telegram_id}: {e}")

        # 1.2 Remove any lingering reply keyboard
        try:
            clean_msg = await bot.send_message(
                chat_id=telegram_id,
                text="🔒",
                reply_markup=ReplyKeyboardRemove()
            )
            await clean_msg.delete()
        except Exception:
            pass

        # 1.3 Send immediate warning card with channels list
        try:
            lang = await get_user_language(telegram_id)
            warning_texts = {
                "uz": (
                    "⚠️ **Diqqat! Siz rasmiy kanalimizdan chiqib ketdingiz.**\n\n"
                    "Kanalga a'zo bo'lmaganingiz sababli **FX ARENA** tizimi va bot imkoniyatlari bloklandi.\n"
                    "Botdan va o'yindan qayta foydalanish uchun quyidagi kanallarga a'zo bo'ling va pastdagi tekshirish tugmasini bosing:"
                ),
                "ru": (
                    "⚠️ **Внимание! Вы покинули наш официальный канал.**\n\n"
                    "Доступ к **FX ARENA** и функциям бота заблокирован.\n"
                    "Чтобы продолжить, подпишитесь на указанные каналы и нажмите кнопку проверки ниже:"
                ),
                "en": (
                    "⚠️ **Attention! You left our official channel.**\n\n"
                    "Access to **FX ARENA** and bot features has been revoked.\n"
                    "To regain access, please rejoin all required channels below:"
                )
            }
            alert_msg = warning_texts.get(lang, warning_texts["uz"])
            markup = mandatory_sub_service.build_subscription_markup(lang, active_channels)
            await bot.send_message(
                chat_id=telegram_id,
                text=alert_msg,
                reply_markup=markup,
                parse_mode="Markdown"
            )
        except Exception as ex:
            logger.debug(f"Could not send channel exit alert to user {telegram_id}: {ex}")

    # 2. USER RE-JOINED CHANNEL
    elif new_status in ("member", "administrator", "creator"):
        logger.info(f"✅ User {telegram_id} joined channel {event.chat.id}. Checking complete status...")
        # Check if user is now subscribed to ALL active channels
        is_sub, _, _, _ = await mandatory_sub_service.check_user_subscription(bot, telegram_id, force_fresh=True)
        if is_sub:
            # Restore Mini App Menu Button
            try:
                play_url = bot_menu_service.get_play_url()
                await bot.set_chat_menu_button(
                    chat_id=telegram_id,
                    menu_button=MenuButtonWebApp(text="🎮 FX ARENA", web_app=WebAppInfo(url=play_url))
                )
            except Exception:
                pass
