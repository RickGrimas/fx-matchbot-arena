"""
Verification script for Phase 3:
1. Duplicate status in Telegram Admin keyboards (status options + root keyboard).
2. Bot Telegram notification dispatch when status is set to 'duplicate'.
3. Web API endpoint accepting 'duplicate' status without 422 error.
4. Clean rollback / cleanup of test records.
"""
import sys
import os
import asyncio
from datetime import datetime
from unittest.mock import AsyncMock, patch

# Add backend directory to sys.path
backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from sqlalchemy import select, delete
from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.models.user_bug_report import UserBugReport, UserFeedback
from app.bot.handlers.admin_feedback import (
    get_status_options_keyboard,
    get_admin_feedback_keyboard,
    handle_set_report_status
)
from app.api.v1.endpoints.system_telemetry import (
    BugReportStatusUpdateRequest,
    update_user_bug_report_status
)


async def run_tests():
    print("=" * 65)
    print("TEST: PHASE 3 DUPLICATE STATUS & RESPECTFUL USER NOTICE")
    print("=" * 65)

    # 1. Test Keyboards
    print("\n[1/4] Verifying Telegram Admin Keyboards for 'duplicate'...")
    status_kb = get_status_options_keyboard(999)
    all_status_cbs = [btn.callback_data for row in status_kb.inline_keyboard for btn in row]
    assert "adm_feed_set_status:999:duplicate" in all_status_cbs, "Duplicate button not found in status keyboard!"
    print("  ✓ 'adm_feed_set_status:999:duplicate' button present in status menu!")

    root_kb = get_admin_feedback_keyboard(999, status="duplicate")
    root_btn_texts = [btn.text for row in root_kb.inline_keyboard for btn in row]
    assert any("Dublikat" in text for text in root_btn_texts), "Duplicate status badge not in root keyboard!"
    print("  ✓ Root keyboard correctly displays '👥 Dublikat (Ma'lum) / Tahrirlash' badge!")

    # 2. Test Schema Validation
    print("\n[2/4] Verifying Pydantic Schema BugReportStatusUpdateRequest...")
    req = BugReportStatusUpdateRequest(status="duplicate", admin_notes="Avval ma'lum qilingan", notify_user=True)
    assert req.status == "duplicate"
    print("  ✓ BugReportStatusUpdateRequest accepted status='duplicate' without validation error!")

    # 3. Test Bot Handler 'handle_set_report_status' for 'duplicate'
    print("\n[3/4] Verifying Bot Status Change & Polite Notification to Player...")
    TEST_TG_ID = 9988771122
    async with AsyncSessionLocal() as session:
        # Create test user
        test_user = User(
            telegram_id=TEST_TG_ID,
            username="duplicate_test_player",
            first_name="DuplicateTest",
            coins=100
        )
        session.add(test_user)
        await session.commit()
        await session.refresh(test_user)

        # Create test bug report
        test_rep = UserFeedback(
            telegram_id=TEST_TG_ID,
            report_type="bug",
            category="wheel",
            description="Baraban to'xtaganda ovoz chertilishi",
            status="pending"
        )
        session.add(test_rep)
        await session.commit()
        await session.refresh(test_rep)
        rep_id = test_rep.id

    mock_callback = AsyncMock()
    mock_callback.from_user.id = 843508714  # Head Admin
    mock_callback.data = f"adm_feed_set_status:{rep_id}:duplicate"
    mock_bot = AsyncMock()

    await handle_set_report_status(mock_callback, mock_bot)

    # Verify DB status updated
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(UserFeedback).where(UserFeedback.id == rep_id))
        updated_rep = res.scalar_one_or_none()
        assert updated_rep.status == "duplicate", f"Expected 'duplicate', got '{updated_rep.status}'"
        print("  ✓ Database report status successfully updated to 'duplicate'!")

    # Verify polite bot DM was sent to player
    assert mock_bot.send_message.called, "bot.send_message was not called!"
    call_args = mock_bot.send_message.call_args[1]
    assert call_args["chat_id"] == TEST_TG_ID, "Message sent to wrong chat_id!"
    assert "boshqa o'yinchi tomonidan allaqachon ma'lum qilingan" in call_args["text"], "Polite duplicate text missing!"
    print("  ✓ Player received polite and respectful notice regarding duplicate issue!")

    # 4. Test Web API Endpoint 'update_user_bug_report_status'
    print("\n[4/4] Verifying Web API Endpoint update_user_bug_report_status for 'duplicate'...")
    mock_api_bot = AsyncMock()
    mock_admin = AsyncMock()
    mock_admin.telegram_id = 843508714

    with patch("app.bot.bot.bot", mock_api_bot):
        async with AsyncSessionLocal() as session:
            api_payload = BugReportStatusUpdateRequest(status="duplicate", admin_notes="Tizimga ma'lum", notify_user=True)
            result = await update_user_bug_report_status(
                report_id=rep_id,
                payload=api_payload,
                db=session,
                admin=mock_admin
            )
            assert result["success"] is True
            assert result["status"] == "duplicate"
            assert result["dm_sent"] is True
            print("  ✓ Web API endpoint returned success=True, status='duplicate', dm_sent=True!")

    # Cleanup test data
    async with AsyncSessionLocal() as session:
        await session.execute(delete(UserFeedback).where(UserFeedback.telegram_id == TEST_TG_ID))
        await session.execute(delete(User).where(User.telegram_id == TEST_TG_ID))
        await session.commit()
    print("  ✓ Test records cleaned up successfully.")

    print("\n" + "=" * 65)
    print("✅ PHASE 3 DUPLICATE STATUS & RESPECTFUL NOTICE PASSED 100%!")
    print("=" * 65)


if __name__ == "__main__":
    asyncio.run(run_tests())
