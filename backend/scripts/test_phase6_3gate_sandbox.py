import os
import sys
import asyncio
from unittest.mock import AsyncMock, MagicMock
from sqlalchemy import select, delete

# Add project root and backend to python path
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
backend_dir = os.path.join(project_root, "backend")
sys.path.insert(0, backend_dir)
sys.path.insert(0, project_root)

from app.db.session import AsyncSessionLocal
from app.models.system_issue import SystemIssue
from app.services.self_healing_service import self_healing_service, HEAD_ADMIN_TELEGRAM_ID
from app.bot.handlers.self_healing import is_authorized_head_admin


async def test_3gate_sandbox():
    print("--- [TEST 1] Testing Gate 1: Isolation Branch Creation ---")
    TEST_ISSUE_ID = 8888
    
    # 1. Create isolation branch
    branch_name = await self_healing_service.create_isolation_branch(TEST_ISSUE_ID)
    assert branch_name == f"fix/issue-{TEST_ISSUE_ID}"
    current_branch = await self_healing_service.get_current_branch()
    assert current_branch == f"fix/issue-{TEST_ISSUE_ID}", f"Expected {branch_name}, got {current_branch}"
    print(f"  ✅ Gate 1: Successfully created and switched to branch '{branch_name}'")

    print("\n--- [TEST 2] Testing Gate 2: Preflight Checks Engine ---")
    # 2. Run Gate 2 preflight checks
    preflight = await self_healing_service.run_preflight_checks(check_frontend=False)
    assert preflight["passed"] is True, f"Preflight checks failed: {preflight['checks_log']}"
    assert any("Python Syntax & Compilation" in msg for msg in preflight["checks_log"])
    print("  ✅ Gate 2: Preflight checks passed with 0 errors!")

    print("\n--- [TEST 3] Testing Gate 3: Proposal Dispatch with GEMINI.md Diagnosis ---")
    # 3. Create dummy SystemIssue in DB
    async with AsyncSessionLocal() as session:
        await session.execute(delete(SystemIssue).where(SystemIssue.id == TEST_ISSUE_ID))
        test_issue = SystemIssue(
            id=TEST_ISSUE_ID,
            issue_hash="test_gate3_hash_8888",
            title="Dead-End Button: 'feed_type:suggestion'",
            error_type="UI_UNHANDLED_CALLBACK",
            error_message="Button unhandled in bot",
            endpoint="tg://callback/feed_type",
            http_method="TG_CALLBACK",
            severity="P2",
            status="open"
        )
        session.add(test_issue)
        await session.commit()

    diagnosis = await self_healing_service.diagnose_root_cause(test_issue)
    
    # Mock bot to verify dispatch
    mock_bot = AsyncMock()
    mock_bot.send_message = AsyncMock()

    dispatched = await self_healing_service.dispatch_proposal_to_head_admin(
        issue_id=TEST_ISSUE_ID,
        title=test_issue.title,
        files_changed=["backend/app/bot/handlers/bug_report.py"],
        diff_stats="1 file changed, 3 insertions(+)",
        diagnosis=diagnosis,
        bot=mock_bot
    )
    assert dispatched is True
    mock_bot.send_message.assert_called_once()
    args, kwargs = mock_bot.send_message.call_args
    assert kwargs["chat_id"] == HEAD_ADMIN_TELEGRAM_ID
    assert "AI SENTINEL XATONI TUZATDI" in kwargs["text"]
    assert "Tizim Mantig'i (GEMINI.md)" in kwargs["text"]
    print(f"  ✅ Gate 3: Proposal successfully formatted and targeted at Head Admin ({HEAD_ADMIN_TELEGRAM_ID})")

    print("\n--- [TEST 4] Testing Gate 3: Security & Authorization Guard ---")
    # Verify authorization filter
    assert is_authorized_head_admin(HEAD_ADMIN_TELEGRAM_ID) is True
    assert is_authorized_head_admin(999999999) is False
    print("  ✅ Security Guard: Only Head Admin (843508714) is authorized to trigger deploy/reject.")

    print("\n--- [TEST 5] Testing Gate 3 Rejection & Branch Cleanup ---")
    # Rejection should delete the fix branch and restore main
    reject_res = await self_healing_service.reject_fix(TEST_ISSUE_ID, admin_id=HEAD_ADMIN_TELEGRAM_ID)
    assert reject_res["success"] is True
    restored_branch = await self_healing_service.get_current_branch()
    assert restored_branch == "main", f"Expected main, got {restored_branch}"
    print(f"  ✅ Gate 3 Rejection: Branch deleted and restored clean '{restored_branch}' branch.")

    # Clean up test DB issue
    async with AsyncSessionLocal() as session:
        await session.execute(delete(SystemIssue).where(SystemIssue.id == TEST_ISSUE_ID))
        await session.commit()

    print("\n🎉 ALL PHASE 6 3-GATE SANDBOX TESTS PASSED 100%!")


if __name__ == "__main__":
    asyncio.run(test_3gate_sandbox())
