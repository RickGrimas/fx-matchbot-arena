import os
import sys
import asyncio
from sqlalchemy import select, delete

# Add project root and backend to python path
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
backend_dir = os.path.join(project_root, "backend")
sys.path.insert(0, backend_dir)
sys.path.insert(0, project_root)

from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.models.system_issue import SystemIssue
from app.services.business_logic_auditor import business_logic_auditor


async def test_business_logic_audit():
    print("--- [TEST 1] Testing Business Logic Auditor & Anomaly Detection ---")
    TEST_TG_ID = 9988771122

    # 1. Clean up any previous test user
    async with AsyncSessionLocal() as session:
        await session.execute(delete(User).where(User.telegram_id == TEST_TG_ID))
        await session.execute(delete(SystemIssue).where(SystemIssue.endpoint.like("audit://%")))
        
        # Create user with 3 intentional anomalies
        bad_user = User(
            telegram_id=TEST_TG_ID,
            username="anomaly_tester",
            coins=-100,        # Anomaly 1: Negative coins (P0)
            lifetime_coins=-50,
            energy=4500,       # Anomaly 2: Energy overflow (P2)
            bonus_spins=-5,    # Anomaly 3: Negative bonus spins (P1)
        )
        session.add(bad_user)
        await session.commit()
        print("  ✓ Created test user with 3 intentional business logic anomalies.")

    # 2. Run Audit without auto-fix
    report1 = await business_logic_auditor.run_audit(auto_fix=False)
    assert report1["success"] is True
    assert report1["status"] == "anomalies_detected"
    assert report1["anomalies_count"] >= 3
    print(f"  ✅ Auditor detected {report1['anomalies_count']} anomalies correctly!")
    
    # Check that SystemIssue was logged for P0/P1 anomalies
    async with AsyncSessionLocal() as session:
        stmt = select(SystemIssue).where(SystemIssue.endpoint == "audit://currency_negative_coins")
        res = await session.execute(stmt)
        issue = res.scalar_one_or_none()
        assert issue is not None, "SystemIssue was not created for CURRENCY_NEGATIVE_COINS!"
        assert issue.severity == "P0"
        print(f"  ✅ P0 Anomaly registered in SystemIssue: {issue.title}")

    # 3. Run Audit WITH auto-fix
    print("\n--- [TEST 2] Testing Autonomous Auto-Fix & Clamping ---")
    report2 = await business_logic_auditor.run_audit(auto_fix=True)
    assert report2["success"] is True
    assert report2["auto_fixed_count"] >= 3
    print(f"  ✅ Auto-fix repaired {report2['auto_fixed_count']} entities.")

    # 4. Verify repaired data in DB
    async with AsyncSessionLocal() as session:
        stmt = select(User).where(User.telegram_id == TEST_TG_ID)
        res = await session.execute(stmt)
        fixed_user = res.scalar_one_or_none()
        assert fixed_user is not None
        assert fixed_user.coins == 0, f"Expected coins=0, got {fixed_user.coins}"
        assert fixed_user.energy == 3000, f"Expected energy=3000, got {fixed_user.energy}"
        assert fixed_user.bonus_spins == 0, f"Expected bonus_spins=0, got {fixed_user.bonus_spins}"
        print(f"  ✅ DB Verification: coins={fixed_user.coins}, energy={fixed_user.energy}, spins={fixed_user.bonus_spins}")

        # 5. Clean up test fixtures
        await session.execute(delete(User).where(User.telegram_id == TEST_TG_ID))
        await session.execute(delete(SystemIssue).where(SystemIssue.endpoint.like("audit://%")))
        await session.commit()
        print("  ✓ Test fixtures purged cleanly.")

    print("\n🎉 ALL BUSINESS LOGIC AUDITOR TESTS PASSED 100%!")


if __name__ == "__main__":
    asyncio.run(test_business_logic_audit())
