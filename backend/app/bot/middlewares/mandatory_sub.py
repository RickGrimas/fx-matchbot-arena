import asyncio
import logging
from typing import Callable, Dict, Any, Awaitable
from aiogram import BaseMiddleware
from aiogram.types import TelegramObject, Message, CallbackQuery, ReplyKeyboardRemove, MenuButtonCommands

from app.services.mandatory_subscription_service import mandatory_sub_service
from app.bot.utils import get_user_language

logger = logging.getLogger("fxtdm.middleware.sub")


class MandatorySubscriptionMiddleware(BaseMiddleware):
    """
    Aiogram 3 Outer Middleware that enforces mandatory channel subscription.
    Regular users cannot send messages or use bot features unless subscribed
    to all active channels configured in the Admin Panel.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, Dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: Dict[str, Any]
    ) -> Any:
        # If mandatory subscription is turned off globally, bypass check immediately
        if not mandatory_sub_service.is_enabled:
            return await handler(event, data)

        # Extract user & chat context
        user = getattr(event, "from_user", None)
        if not user or user.is_bot:
            return await handler(event, data)

        telegram_id = user.id

        bot = data.get("bot")
        if not bot:
            return await handler(event, data)

        # 1. Super Admins bypass mandatory channel subscription completely
        if mandatory_sub_service.is_super_admin_sync(telegram_id) or await mandatory_sub_service.is_super_admin(telegram_id):
            return await handler(event, data)

        # 2. Sub-Admins only bypass emergency recovery and admin commands
        if isinstance(event, Message) and event.text:
            txt = event.text.strip().lower()
            if txt.startswith("/admin_recover") or txt.startswith("/recover") or txt.startswith("/superadmin") or txt == "/admin":
                from app.services.bot_menu_service import bot_menu_service
                if bot_menu_service.is_admin_sync(telegram_id):
                    return await handler(event, data)
        elif isinstance(event, CallbackQuery) and event.data:
            if event.data.startswith("admin_") or event.data.startswith("superadmin_"):
                return await handler(event, data)

        # Handle CallbackQuery events
        if isinstance(event, CallbackQuery):
            # Allow the check_subscription callback to reach its handler
            if event.data == "check_subscription":
                return await handler(event, data)

            # For all other callbacks, verify user is subscribed
            is_sub, channels, status_code, seconds_left = await mandatory_sub_service.check_user_subscription(bot, telegram_id)
            if not is_sub:
                lang = await get_user_language(telegram_id)
                alert_text = mandatory_sub_service.get_not_joined_alert(lang)
                await event.answer(alert_text, show_alert=True)
                return None

            return await handler(event, data)

        # Handle Message events
        if isinstance(event, Message):
            # Only enforce in private 1v1 chats with the bot
            if event.chat.type != "private":
                return await handler(event, data)

            # Check membership
            is_sub, channels, status_code, seconds_left = await mandatory_sub_service.check_user_subscription(bot, telegram_id)
            if not is_sub:
                # 1. Immediately reset chat menu button to standard commands in background (zero blocking delay)
                asyncio.create_task(bot.set_chat_menu_button(chat_id=telegram_id, menu_button=MenuButtonCommands()))

                # 2. If user sent a non-/start text (meaning they clicked an old reply button), remove reply keyboard in background
                if event.text and not event.text.startswith("/start"):
                    async def _remove_old_keyboard():
                        try:
                            clean_msg = await bot.send_message(chat_id=telegram_id, text="🔒", reply_markup=ReplyKeyboardRemove())
                            await clean_msg.delete()
                        except Exception:
                            pass
                    asyncio.create_task(_remove_old_keyboard())

                # 3. Preserve referral attribution asynchronously without slowing down response
                if event.text and event.text.startswith("/start"):
                    from app.services.referral_service import referral_service
                    from app.bot.utils import get_or_create_user
                    ref_id = referral_service.parse_referral_param(event.text)
                    if ref_id:
                        asyncio.create_task(get_or_create_user(
                            telegram_id=telegram_id,
                            username=user.username,
                            first_name=getattr(user, "first_name", None),
                            referrer_tg_id=ref_id,
                            qualify_now=False,
                        ))

                # 4. Deliver subscription instruction card instantly to the user
                lang = await get_user_language(telegram_id)
                text = mandatory_sub_service.get_instruction_text(lang)
                markup = mandatory_sub_service.build_subscription_markup(lang, channels)
                await event.answer(text, reply_markup=markup, parse_mode="Markdown")
                return None

            return await handler(event, data)

        return await handler(event, data)
