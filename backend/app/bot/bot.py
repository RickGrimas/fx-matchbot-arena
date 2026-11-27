import logging
from typing import Optional
from aiogram import Bot, Dispatcher
from aiogram.enums import ParseMode
from aiogram.fsm.storage.memory import MemoryStorage

from app.core.config import settings

logger = logging.getLogger(__name__)


def create_bot() -> Optional[Bot]:
    """Instantiate Aiogram Bot instance with graceful fallback."""
    if not settings.BOT_TOKEN or settings.BOT_TOKEN == "your_bot_token_here":
        logger.warning("BOT_TOKEN is not configured or placeholder. Bot operations will run in mock/standby mode.")
        return None
    try:
        return Bot(token=settings.BOT_TOKEN)
    except Exception as e:
        logger.warning(f"Failed to instantiate Aiogram Bot: {e}")
        return None


_dispatcher_instance: Optional[Dispatcher] = None


def create_dispatcher() -> Dispatcher:
    """Instantiate Dispatcher and register all bot routers (Singleton)."""
    global _dispatcher_instance
    if _dispatcher_instance is not None:
        return _dispatcher_instance

    dp = Dispatcher(storage=MemoryStorage())
    
    try:
        from app.bot.handlers import (
            start,
            settings as settings_handler,
            admin_recovery,
            menu,
            ai_assistant,
            matchmaking_bot,
            superadmin_ai,
            chat_member,
            bug_report,
            self_healing,
            admin_feedback,
            watchdog
        )
        # Register mandatory subscription outer middleware
        from app.bot.middlewares import MandatorySubscriptionMiddleware
        dp.message.outer_middleware(MandatorySubscriptionMiddleware())
        dp.callback_query.outer_middleware(MandatorySubscriptionMiddleware())

        # Register routers in optimal precedence order (menu and direct actions first)
        dp.include_router(chat_member.router)
        dp.include_router(start.router)
        dp.include_router(self_healing.router)
        dp.include_router(admin_feedback.router)
        dp.include_router(bug_report.router)
        dp.include_router(menu.router)
        dp.include_router(settings_handler.router)
        dp.include_router(ai_assistant.router)
        dp.include_router(matchmaking_bot.router)
        dp.include_router(admin_recovery.router)
        dp.include_router(superadmin_ai.router)
        # Terminal Watchdog Router (Must remain last to catch all dead-ends)
        dp.include_router(watchdog.router)

        # Global Telegram Bot Exception Handler
        @dp.error()
        async def global_bot_error_handler(event):
            """
            Catch-all handler for unhandled exceptions in any Aiogram router/handler.
            Ensures bot runtime crashes are safely captured into `system_issues`.
            """
            exc = getattr(event, "exception", None)
            if not exc:
                return
            logger.error(f"Telegram Bot Router Exception: {exc}", exc_info=True)
            try:
                from app.services.telemetry_service import telemetry_service
                update = getattr(event, "update", None)
                event_type = getattr(update, "event_type", "unknown") if update else "unknown"
                user_id = None
                if update:
                    if getattr(update, "message", None) and getattr(update.message, "from_user", None):
                        user_id = update.message.from_user.id
                    elif getattr(update, "callback_query", None) and getattr(update.callback_query, "from_user", None):
                        user_id = update.callback_query.from_user.id
                
                await telemetry_service.log_unhandled_exception(
                    error=exc,
                    endpoint=f"tg://handler/{event_type}",
                    http_method="BOT_UPDATE",
                    severity="P1",
                    custom_notes=f"Aiogram 3 Unhandled Error in event '{event_type}', user_id={user_id}"
                )
            except Exception as te:
                logger.debug(f"Failed to record bot error in telemetry: {te}")
    except Exception as e:
        logger.warning(f"Error registering bot routers: {e}")
        
    _dispatcher_instance = dp
    return dp


bot: Optional[Bot] = create_bot()
dp: Dispatcher = create_dispatcher()
