import os
import sys
import asyncio
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock

# Add project root and backend to python path
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
backend_dir = os.path.join(project_root, "backend")
sys.path.insert(0, backend_dir)
sys.path.insert(0, project_root)

from aiogram.fsm.context import FSMContext
from aiogram.fsm.storage.memory import MemoryStorage, StorageKey
from aiogram.types import CallbackQuery, User, Message, Chat
from sqlalchemy import select, delete

from app.db.session import AsyncSessionLocal
from app.models.system_issue import SystemIssue
from app.bot.bot import create_dispatcher
from app.services.telemetry_service import telemetry_service
from app.bot.handlers.watchdog import unhandled_callback_watchdog


async def test_watchdog_direct():
    print("--- [TEST 1] Testing unhandled_callback_watchdog directly ---")
    mock_user = User(id=777888999, is_bot=False, first_name="Tester", username="tester_watchdog")
    mock_chat = Chat(id=777888999, type="private")
    mock_msg = Message(
        message_id=999,
        date=datetime.now(timezone.utc),
        chat=mock_chat,
        from_user=mock_user,
        text="Sample screen text"
    )
    
    mock_callback = AsyncMock(spec=CallbackQuery)
    mock_callback.from_user = mock_user
    mock_callback.message = mock_msg
    mock_callback.data = "test_broken_button:sub_action_1"
    
    storage = MemoryStorage()
    key = StorageKey(bot_id=123, chat_id=777888999, user_id=777888999)
    state = FSMContext(storage=storage, key=key)
    await state.clear()
    
    # Clean up any existing test issue
    async with AsyncSessionLocal() as session:
        await session.execute(
            delete(SystemIssue).where(SystemIssue.endpoint.like("tg://callback/test_broken_button%"))
        )
        await session.commit()
    
    # 1. Call watchdog first time
    await unhandled_callback_watchdog(mock_callback, state)
    
    # Check that answer was called
    mock_callback.answer.assert_called_once()
    args, kwargs = mock_callback.answer.call_args
    assert kwargs.get("show_alert") is True
    print("  ✅ Watchdog successfully called callback.answer(show_alert=True)")
    
    # Check DB entry
    async with AsyncSessionLocal() as session:
        stmt = select(SystemIssue).where(SystemIssue.endpoint == "tg://callback/test_broken_button")
        res = await session.execute(stmt)
        issue = res.scalar_one_or_none()
        assert issue is not None, "SystemIssue was not created in DB!"
        assert issue.error_type == "UI_UNHANDLED_CALLBACK"
        assert issue.occurrences_count == 1
        assert "test_broken_button:sub_action_1" in issue.error_message
        print(f"  ✅ SystemIssue created: id={issue.id}, occurrences={issue.occurrences_count}, type={issue.error_type}")
    
    # 2. Call watchdog second time (same button) to test deduplication & increment
    mock_callback.reset_mock()
    await unhandled_callback_watchdog(mock_callback, state)
    
    async with AsyncSessionLocal() as session:
        stmt = select(SystemIssue).where(SystemIssue.endpoint == "tg://callback/test_broken_button")
        res = await session.execute(stmt)
        issue = res.scalar_one_or_none()
        assert issue is not None
        assert issue.occurrences_count == 2, f"Expected occurrences=2, got {issue.occurrences_count}"
        print(f"  ✅ SystemIssue deduplicated and incremented to occurrences={issue.occurrences_count}")


async def test_watchdog_in_dispatcher():
    print("\n--- [TEST 2] Testing watchdog inside full Dispatcher hierarchy ---")
    dp = create_dispatcher()
    
    # Verify watchdog router is registered as terminal router
    router_names = [r.name for r in dp.sub_routers]
    print(f"  Registered routers: {router_names}")
    assert "watchdog" in router_names, "Watchdog router not found in Dispatcher sub_routers!"
    assert router_names[-1] == "watchdog", f"Watchdog router is not last! Found: {router_names[-1]}"
    print("  ✅ Watchdog is verified to be the TERMINAL (last) router in Dispatcher")


async def main():
    try:
        await test_watchdog_direct()
        await test_watchdog_in_dispatcher()
        print("\n🎉 ALL PHASE 1 WATCHDOG TESTS PASSED 100%!")
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
