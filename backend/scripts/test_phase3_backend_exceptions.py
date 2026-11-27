import os
import sys
import asyncio
from unittest.mock import AsyncMock, MagicMock
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select, delete
from sqlalchemy.exc import OperationalError, IntegrityError

# Add project root and backend to python path
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
backend_dir = os.path.join(project_root, "backend")
sys.path.insert(0, backend_dir)
sys.path.insert(0, project_root)

from app.main import app
from app.db.session import AsyncSessionLocal
from app.models.system_issue import SystemIssue
from app.services.telemetry_service import telemetry_service
from app.bot.bot import create_dispatcher


async def test_database_p0_escalation():
    print("--- [TEST 1] Testing Database Exception P0 Escalation ---")
    
    # 1. Simulate OperationalError (e.g. database connection lost)
    db_exc = OperationalError("connection to server at 'supabase.co' failed: Connection refused", None, None)
    issue_id = await telemetry_service.log_unhandled_exception(
        error=db_exc,
        endpoint="/api/v1/coins/tap",
        http_method="POST",
        severity="P1"  # Initial severity P1 should be auto-elevated to P0
    )
    assert issue_id is not None
    
    async with AsyncSessionLocal() as session:
        stmt = select(SystemIssue).where(SystemIssue.id == issue_id)
        res = await session.execute(stmt)
        issue = res.scalar_one_or_none()
        assert issue is not None
        assert issue.severity == "P0", f"Expected P0 escalation, got {issue.severity}"
        assert "OperationalError" in issue.error_type
        print(f"  ✅ OperationalError auto-elevated to [{issue.severity}]: {issue.title}")


async def test_bot_global_error_handler():
    print("\n--- [TEST 2] Testing Telegram Bot @dp.error() Handler ---")
    dp = create_dispatcher()
    
    # Verify error handler is registered in dp.errors
    assert len(dp.errors.handlers) > 0, "No error handlers registered in dp.errors!"
    print(f"  ✅ Dispatcher has {len(dp.errors.handlers)} global error handler(s) registered")
    
    # Test error dispatch
    mock_event = MagicMock()
    mock_event.exception = ZeroDivisionError("division by zero inside bot handler")
    mock_event.update = MagicMock()
    mock_event.update.event_type = "message"
    mock_event.update.message.from_user.id = 88990011
    
    # Directly invoke the registered error handler
    handler_fn = dp.errors.handlers[0].callback
    await handler_fn(mock_event)
    
    # Verify in DB
    async with AsyncSessionLocal() as session:
        stmt = select(SystemIssue).where(SystemIssue.error_message.like("%division by zero inside bot handler%"))
        res = await session.execute(stmt)
        issue = res.scalar_one_or_none()
        assert issue is not None
        assert issue.endpoint == "tg://handler/message"
        assert issue.http_method == "BOT_UPDATE"
        print(f"  ✅ Bot error successfully captured into SystemIssue (ID: {issue.id}, endpoint: {issue.endpoint})")


async def main():
    try:
        await test_database_p0_escalation()
        await test_bot_global_error_handler()
        print("\n🎉 ALL PHASE 3 BACKEND EXCEPTION TESTS PASSED 100%!")
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    asyncio.run(main())
