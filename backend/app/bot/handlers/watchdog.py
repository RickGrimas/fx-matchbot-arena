import logging
from typing import Optional
from aiogram import Router
from aiogram.fsm.context import FSMContext
from aiogram.types import CallbackQuery, Message

from app.services.telemetry_service import telemetry_service

logger = logging.getLogger("fxtdm.bot.watchdog")

router = Router(name="watchdog")


@router.callback_query()
async def unhandled_callback_watchdog(callback: CallbackQuery, state: FSMContext):
    """
    Terminal fallback for any callback query that was not matched by previous routers.
    1. Immediately answers the callback to stop client-side loading spinners.
    2. Shows a user-friendly alert message.
    3. Asynchronously records the event into `SystemIssue` telemetry as UI_UNHANDLED_CALLBACK.
    """
    user_id = callback.from_user.id if callback.from_user else 0
    username = callback.from_user.username if callback.from_user else None
    callback_data = callback.data or "unknown"
    current_state = await state.get_state()
    message_text = callback.message.text if callback.message else None

    logger.warning(
        f"🚨 Dead-end callback intercepted by watchdog: data='{callback_data}', "
        f"user_id={user_id}, state='{current_state}'"
    )

    # 1. Inform user and cancel loading spinner
    try:
        await callback.answer(
            "⚠️ Ushbu bo'limda texnik yangilanish ketmoqda. Iltimos, qayta urinib ko'ring.",
            show_alert=True
        )
    except Exception as e:
        logger.debug(f"Failed to answer unhandled callback: {e}")

    # 2. Record into system_issues telemetry
    try:
        await telemetry_service.log_unhandled_ui_action(
            callback_data=callback_data,
            user_id=user_id,
            username=username,
            fsm_state=current_state,
            message_text=message_text,
            severity="P2"
        )
    except Exception as te_err:
        logger.error(f"Failed to log unhandled callback into telemetry: {te_err}")
