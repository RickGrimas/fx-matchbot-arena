import os
import sys
import asyncio
from unittest.mock import AsyncMock
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select, delete
from sqlalchemy.exc import OperationalError

# Add project root and backend to python path
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
backend_dir = os.path.join(project_root, "backend")
sys.path.insert(0, backend_dir)
sys.path.insert(0, project_root)

from app.main import app
from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.models.system_issue import SystemIssue
from app.services.telemetry_service import telemetry_service
from app.services.business_logic_auditor import business_logic_auditor
from app.services.self_healing_service import self_healing_service, HEAD_ADMIN_TELEGRAM_ID
from app.bot.handlers.self_healing import is_authorized_head_admin


async def test_full_sentinel_e2e():
    print("======================================================================")
    print("🛡️  STARTING FX OMNISCIENT SENTINEL AI - FULL E2E SUITE")
    print("======================================================================\n")

    transport = ASGITransport(app=app)
    
    # Clean up test markers
    async with AsyncSessionLocal() as session:
        await session.execute(delete(SystemIssue).where(SystemIssue.issue_hash.like("e2e_sentinel_%")))
        await session.commit()

    # ---------------------------------------------------------
    # LAYER 1: Telegram Bot Dead-End Callback Watchdog
    # ---------------------------------------------------------
    print("[LAYER 1/4] Testing Telegram Bot UI/UX Watchdog Catch...")
    ui_issue_id = await telemetry_service.log_unhandled_ui_action(
        callback_data="test_e2e_button:action_x",
        user_id=11223344,
        username="e2e_player",
        fsm_state=None,
        message_text="E2E test screen text"
    )
    assert ui_issue_id is not None
    print(f"  ✓ Layer 1 captured dead-end callback into SystemIssue #{ui_issue_id}")

    # ---------------------------------------------------------
    # LAYER 2: Mini App & Frontend Client Telemetry Radar
    # ---------------------------------------------------------
    print("\n[LAYER 2/4] Testing Mini App Client Runtime Telemetry...")
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        resp = await ac.post("/api/v1/system/client-telemetry", json={
            "error_message": "WebGL context lost on 3D Coin token=secret_auth_token",
            "component": "ThreeCoin_E2E",
            "severity": "P2"
        })
        assert resp.status_code == 200
        client_issue_id = resp.json()["issue_id"]
        assert client_issue_id is not None
        print(f"  ✓ Layer 2 ingested frontend WebGL context loss into SystemIssue #{client_issue_id}")

    # ---------------------------------------------------------
    # LAYER 3: Backend Database Exception & P0 Auto-Escalation
    # ---------------------------------------------------------
    print("\n[LAYER 3/4] Testing Backend Database P0 Escalation...")
    db_exc = OperationalError("connection to server failed: Deadlock detected", None, None)
    db_issue_id = await telemetry_service.log_unhandled_exception(
        error=db_exc,
        endpoint="/api/v1/coins/tap",
        http_method="POST",
        severity="P1"
    )
    assert db_issue_id is not None
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(SystemIssue).where(SystemIssue.id == db_issue_id))
        issue = res.scalar_one()
        assert issue.severity == "P0", f"Expected P0 escalation, got {issue.severity}"
        print(f"  ✓ Layer 3 successfully escalated OperationalError to [{issue.severity}]")

    # ---------------------------------------------------------
    # LAYER 4: Business Logic & Economy Integrity Auditor
    # ---------------------------------------------------------
    print("\n[LAYER 4/4] Testing Business Logic & Economy Auditor...")
    TEST_USER_TG = 5544332211
    async with AsyncSessionLocal() as session:
        await session.execute(delete(User).where(User.telegram_id == TEST_USER_TG))
        bad_u = User(
            telegram_id=TEST_USER_TG,
            username="bad_economy_user",
            coins=-250,
            lifetime_coins=100,
            energy=4000,
            bonus_spins=-2
        )
        session.add(bad_u)
        await session.commit()

    audit_res = await business_logic_auditor.run_audit(auto_fix=True)
    assert audit_res["success"] is True
    assert audit_res["auto_fixed_count"] >= 3
    print(f"  ✓ Layer 4 detected & auto-fixed {audit_res['auto_fixed_count']} economy anomalies")

    # Verify repaired user
    async with AsyncSessionLocal() as session:
        res = await session.execute(select(User).where(User.telegram_id == TEST_USER_TG))
        fixed_u = res.scalar_one()
        assert fixed_u.coins == 0
        assert fixed_u.energy == 3000
        assert fixed_u.bonus_spins == 0
        await session.execute(delete(User).where(User.telegram_id == TEST_USER_TG))
        await session.commit()
        print("  ✓ User state normalized to coins=0, energy=3000, bonus_spins=0")

    # ---------------------------------------------------------
    # ENGINE: GEMINI.md Root Cause Analysis & Triaging
    # ---------------------------------------------------------
    print("\n[ENGINE] Testing GEMINI.md Root Cause Engine...")
    diag_ui = await self_healing_service.diagnose_and_triage_issue(ui_issue_id)
    assert diag_ui["success"] is True
    assert diag_ui["status"] == "triaged"
    assert "qotib turish" in str(diag_ui["diagnosis"]["gemini_policy_violated"]) or "Telegram bot" in str(diag_ui["diagnosis"]["gemini_policy_violated"])
    print(f"  ✓ GEMINI.md diagnosis triaged issue #{ui_issue_id} with policy: {diag_ui['diagnosis']['gemini_policy_violated'][:60]}...")

    # ---------------------------------------------------------
    # 3-GATE SANDBOX: Gate 1-2-3 Verification & Security Guard
    # ---------------------------------------------------------
    print("\n[SANDBOX] Testing 3-Gate Sandbox & Head Admin RBAC...")
    # Gate 1
    branch = await self_healing_service.create_isolation_branch(ui_issue_id)
    assert branch == f"fix/issue-{ui_issue_id}"
    # Gate 2
    preflight = await self_healing_service.run_preflight_checks()
    assert preflight["passed"] is True
    # Gate 3 Security Guard
    assert is_authorized_head_admin(HEAD_ADMIN_TELEGRAM_ID) is True
    assert is_authorized_head_admin(111222333) is False
    # Cleanup rejection
    reject_res = await self_healing_service.reject_fix(ui_issue_id, admin_id=HEAD_ADMIN_TELEGRAM_ID)
    assert reject_res["success"] is True
    assert await self_healing_service.get_current_branch() == "main"
    print("  ✓ 3-Gate Sandbox: Branch isolation -> Preflight checks -> RBAC Guard -> Clean rejection verified.")

    # ---------------------------------------------------------
    # HUD: Secret Room Telemetry Health Report & 4 Categories
    # ---------------------------------------------------------
    print("\n[HUD] Testing Secret Room Telemetry HUD Radar Ingestion...")
    async with AsyncSessionLocal() as session:
        report = await telemetry_service.get_system_health_report(session)
        assert "categories" in report["issues"]
        cats = report["issues"]["categories"]
        assert "ui_callbacks" in cats
        assert "client_runtime" in cats
        assert "backend_exceptions" in cats
        assert "business_logic" in cats
        print(f"  ✓ Secret Room Telemetry HUD reports 4 radar categories: {cats}")

    # Clean up test issues
    async with AsyncSessionLocal() as session:
        await session.execute(
            delete(SystemIssue).where(
                SystemIssue.id.in_([ui_issue_id, client_issue_id, db_issue_id])
            )
        )
        await session.commit()

    print("\n======================================================================")
    print("🎉 ALL 7 PHASES OF FX OMNISCIENT SENTINEL AI PASSED 100% WITH ZERO ERRORS!")
    print("======================================================================")


if __name__ == "__main__":
    asyncio.run(test_full_sentinel_e2e())
