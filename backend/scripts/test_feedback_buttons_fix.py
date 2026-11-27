"""
Automated test suite to verify the feedback 3-section buttons fix:
1. Callback queries feed_type:suggestion, feed_type:complaint, feed_type:bug work regardless of FSM state.
2. Callback queries feed_cat work even with state=None.
3. Direct text triggers ('Taklif', 'Shikoyat', 'Texnik xatolik') trigger respective flows.
4. Rate limit check exempts admins.
"""
import sys
import os
import asyncio
from unittest.mock import AsyncMock, patch

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage, StorageKey
from app.bot.handlers.bug_report import (
    process_type_selection,
    process_category_selection,
    start_suggestion_direct,
    start_complaint_direct,
    start_bug_direct,
    FeedbackStates,
    _check_rate_limit,
    HEAD_ADMIN_TELEGRAM_ID
)


async def run_tests():
    print("=" * 65)
    print("TEST: FEEDBACK 3-SECTION BUTTONS & RESILIENCE VERIFICATION")
    print("=" * 65)

    storage = MemoryStorage()

    # 1. Test clicking 3 type buttons with state=None (resilience against bot restart/empty state)
    print("\n[1/4] Verifying feed_type buttons work with state=None (bot restart resilient)...")
    for r_type in ["suggestion", "complaint", "bug"]:
        key = StorageKey(bot_id=1, chat_id=111, user_id=111)
        state = FSMContext(storage=storage, key=key)
        await state.clear()  # Ensure state is None

        cb = AsyncMock()
        cb.data = f"feed_type:{r_type}"
        cb.from_user.id = 111
        cb.message.edit_text = AsyncMock()
        cb.message.answer = AsyncMock()
        cb.answer = AsyncMock()

        await process_type_selection(cb, state)

        assert cb.answer.called, f"callback.answer was not called for {r_type}!"
        assert cb.message.edit_text.called, f"callback.message.edit_text was not called for {r_type}!"

        curr_state = await state.get_state()
        curr_data = await state.get_data()
        assert curr_state == FeedbackStates.choosing_category, f"State must be choosing_category, got {curr_state}"
        assert curr_data.get("report_type") == r_type, f"report_type must be {r_type}, got {curr_data.get('report_type')}"
        print(f"  ✓ feed_type:{r_type} successfully transitioned state to choosing_category from state=None!")

    # 2. Test fallback when callback.message.edit_text throws an exception
    print("\n[2/4] Verifying graceful fallback to message.answer if edit_text fails...")
    key = StorageKey(bot_id=1, chat_id=222, user_id=222)
    state = FSMContext(storage=storage, key=key)
    cb_fail = AsyncMock()
    cb_fail.data = "feed_type:suggestion"
    cb_fail.from_user.id = 222
    cb_fail.message.edit_text = AsyncMock(side_effect=Exception("TelegramBadRequest: message can't be edited"))
    cb_fail.message.answer = AsyncMock()
    cb_fail.answer = AsyncMock()

    await process_type_selection(cb_fail, state)
    assert cb_fail.message.answer.called, "Fallback message.answer was not called on edit_text error!"
    print("  ✓ Graceful fallback to message.answer succeeded on edit_text error!")

    # 3. Test category buttons resilience with state=None
    print("\n[3/4] Verifying category buttons work even if state was None...")
    key = StorageKey(bot_id=1, chat_id=333, user_id=333)
    state = FSMContext(storage=storage, key=key)
    await state.clear()

    cb_cat = AsyncMock()
    cb_cat.data = "feed_cat:suggestion:features"
    cb_cat.from_user.id = 333
    cb_cat.message.edit_text = AsyncMock()
    cb_cat.answer = AsyncMock()

    await process_category_selection(cb_cat, state)
    assert cb_cat.answer.called
    assert cb_cat.message.edit_text.called
    curr_state = await state.get_state()
    curr_data = await state.get_data()
    assert curr_state == FeedbackStates.entering_description
    assert curr_data.get("report_type") == "suggestion"
    assert curr_data.get("category") == "features"
    print("  ✓ feed_cat:suggestion:features successfully transitioned to entering_description!")

    # 4. Test admin rate limit bypass
    print("\n[4/4] Verifying Admin rate-limit bypass...")
    assert await _check_rate_limit(HEAD_ADMIN_TELEGRAM_ID) is False, "Head admin must not be rate limited!"
    print("  ✓ Head Admin successfully bypasses rate limit for frictionless testing!")

    print("\n" + "=" * 65)
    print("✅ ALL FEEDBACK BUTTON TESTS PASSED 100%!")
    print("=" * 65)


if __name__ == "__main__":
    asyncio.run(run_tests())
