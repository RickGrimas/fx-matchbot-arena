import os
import sys
import asyncio
from datetime import datetime
from sqlalchemy import select, delete

# Add project root and backend to python path
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
backend_dir = os.path.join(project_root, "backend")
sys.path.insert(0, backend_dir)
sys.path.insert(0, project_root)

from app.db.session import AsyncSessionLocal
from app.models.system_issue import SystemIssue
from app.services.self_healing_service import self_healing_service


async def test_root_cause_engine():
    print("--- [TEST 1] Testing GEMINI.md Rules Extraction ---")
    rules = self_healing_service.load_gemini_rules_summary()
    assert "ECOSYSTEM_SCOPE" in rules
    assert "ZERO_UI_HANG" in rules
    assert "ENERGY_RULE" in rules
    assert "SERVER_AUTHORITY" in rules
    print("  ✅ Extracted GEMINI.md core rules successfully.")

    print("\n--- [TEST 2] Testing Multi-Category Root Cause Diagnosis ---")
    async with AsyncSessionLocal() as session:
        # 1. Test UI Callback Issue Diagnosis
        ui_issue = SystemIssue(
            issue_hash="diag_test_hash_ui_1",
            title="Dead-End Button: 'feed_type:suggestion'",
            error_type="UI_UNHANDLED_CALLBACK",
            error_message="Foydalanuvchi @player bosgan 'feed_type:suggestion' tugmasi uchun aktiv handler topilmadi.",
            endpoint="tg://callback/feed_type:suggestion",
            http_method="TG_CALLBACK",
            severity="P2",
            status="open"
        )
        session.add(ui_issue)

        # 2. Test Client Runtime Issue Diagnosis
        client_issue = SystemIssue(
            issue_hash="diag_test_hash_client_1",
            title="Client Error (ThreeCoin): WebGL context lost",
            error_type="CLIENT_RUNTIME_ERROR",
            error_message="WebGL context lost on 3D Coin canvas",
            endpoint="frontend://threecoin",
            http_method="CLIENT_JS",
            severity="P2",
            status="open"
        )
        session.add(client_issue)

        # 3. Test Business Logic Anomaly Diagnosis
        logic_issue = SystemIssue(
            issue_hash="diag_test_hash_logic_1",
            title="Anomaly: [CURRENCY_NEGATIVE_COINS] User #10 coins=-100",
            error_type="BUSINESS_LOGIC_ANOMALY",
            error_message="Business Rule Violated: CURRENCY_NEGATIVE_COINS. Field 'coins' has value -100.",
            endpoint="audit://currency_negative_coins",
            http_method="INTERNAL_AUDIT",
            severity="P0",
            status="open"
        )
        session.add(logic_issue)

        await session.commit()
        await session.refresh(ui_issue)
        await session.refresh(client_issue)
        await session.refresh(logic_issue)

    # Run Diagnosis on UI issue
    diag_ui = await self_healing_service.diagnose_and_triage_issue(ui_issue.id)
    assert diag_ui["success"] is True
    assert diag_ui["status"] == "triaged"
    assert "bug_report.py" in str(diag_ui["diagnosis"]["target_files"])
    print(f"  ✅ UI Diagnosis: {diag_ui['diagnosis']['root_cause'][:60]}... -> Targets: {diag_ui['diagnosis']['target_files']}")

    # Run Diagnosis on Client issue
    diag_client = await self_healing_service.diagnose_and_triage_issue(client_issue.id)
    assert diag_client["success"] is True
    assert "ThreeCoin.svelte" in str(diag_client["diagnosis"]["target_files"])
    print(f"  ✅ Client Diagnosis: {diag_client['diagnosis']['root_cause'][:60]}... -> Targets: {diag_client['diagnosis']['target_files']}")

    # Run Diagnosis on Business Logic issue
    diag_logic = await self_healing_service.diagnose_and_triage_issue(logic_issue.id)
    assert diag_logic["success"] is True
    assert "business_logic_auditor" in str(diag_logic["diagnosis"]["target_files"])
    print(f"  ✅ Logic Diagnosis: {diag_logic['diagnosis']['root_cause'][:60]}... -> Targets: {diag_logic['diagnosis']['target_files']}")

    # Verify updated resolution_notes in database
    async with AsyncSessionLocal() as session:
        stmt = select(SystemIssue).where(SystemIssue.id == ui_issue.id)
        res = await session.execute(stmt)
        updated_ui = res.scalar_one_or_none()
        assert updated_ui.status == "triaged"
        assert "AI Sentinel Root Cause Analysis" in updated_ui.resolution_notes
        print("  ✅ Verified SystemIssue updated with resolution_notes and status='triaged'")

        # Clean up test fixtures
        await session.execute(delete(SystemIssue).where(SystemIssue.issue_hash.like("diag_test_hash_%")))
        await session.commit()
        print("  ✓ Test fixtures purged cleanly.")

    print("\n🎉 ALL PHASE 5 ROOT CAUSE ENGINE TESTS PASSED 100%!")


if __name__ == "__main__":
    asyncio.run(test_root_cause_engine())
