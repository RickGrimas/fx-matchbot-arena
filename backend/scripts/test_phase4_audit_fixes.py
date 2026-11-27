import asyncio
import os
import sys

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy import select
from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.models.user_bug_report import UserBugReport
from app.services.telemetry_service import telemetry_service

async def test_phase4_concurrency_and_telemetry():
    print("=== TEST PHASE 4: CONCURRENCY LOCKING & PAGINATION TELEMETRY ===")
    
    test_tg_id = 999888777
    
    async with AsyncSessionLocal() as session:
        # 1. Setup or clean test user
        stmt_u = select(User).where(User.telegram_id == test_tg_id)
        res_u = await session.execute(stmt_u)
        user = res_u.scalar_one_or_none()
        if not user:
            user = User(
                telegram_id=test_tg_id,
                username="test_concurrency_user",
                first_name="Concurrency Tester",
                coins=1000,
                bonus_spins=5
            )
            session.add(user)
            await session.commit()
            await session.refresh(user)
        else:
            user.coins = 1000
            user.bonus_spins = 5
            await session.commit()
            await session.refresh(user)

        initial_coins = user.coins
        initial_spins = user.bonus_spins
        print(f"Test User Initial Balance: {initial_coins} coins, {initial_spins} spins")

        # 2. Create fresh test bug report
        rep = UserBugReport(
            telegram_id=test_tg_id,
            report_type="bug",
            description="Phase 4 Race Condition Test Bug Report",
            status="pending",
            reward_granted=False
        )
        session.add(rep)
        await session.commit()
        await session.refresh(rep)
        report_id = rep.id
        print(f"Created Test Report #{report_id} with reward_granted=False")

    # 3. Simulate 2 concurrent bounty grant requests attempting to award the exact same report
    print("\nSimulating 2 concurrent bounty grant calls (Race-Condition test)...")
    
    async def grant_call(caller_id: int):
        return await telemetry_service.reward_bug_reporter(
            report_id=report_id,
            reward_coins=150,
            reward_spins=2,
            reward_type="bug_bounty",
            admin_notes=f"Caller {caller_id} test reward",
            bot=None
        )

    res1, res2 = await asyncio.gather(
        grant_call(1),
        grant_call(2)
    )

    print(f"Call 1 Result: success={res1.get('success')}, error={res1.get('error')}")
    print(f"Call 2 Result: success={res2.get('success')}, error={res2.get('error')}")

    # Exactly ONE must succeed and ONE must fail
    success_count = sum([1 for r in (res1, res2) if r.get("success") is True])
    fail_count = sum([1 for r in (res1, res2) if r.get("success") is False])
    
    assert success_count == 1, f"Expected exactly 1 success, got {success_count}"
    assert fail_count == 1, f"Expected exactly 1 fail, got {fail_count}"
    print("✓ Concurrency protection confirmed: Exactly 1 call succeeded and 1 was rejected!")

    # 4. Verify user balance was credited ONLY ONCE (+150 coins, +2 spins)
    async with AsyncSessionLocal() as session:
        stmt_u = select(User).where(User.telegram_id == test_tg_id)
        res_u = await session.execute(stmt_u)
        user = res_u.scalar_one_or_none()
        
        expected_coins = initial_coins + 150
        expected_spins = initial_spins + 2
        print(f"Final User Balance: {user.coins} coins (expected {expected_coins}), {user.bonus_spins} spins (expected {expected_spins})")
        
        assert user.coins == expected_coins, f"Coins double-credited! {user.coins} != {expected_coins}"
        assert user.bonus_spins == expected_spins, f"Spins double-credited! {user.bonus_spins} != {expected_spins}"
        print("✓ Balance integrity verified: No double-crediting occurred!")

        # 5. Verify list endpoint pagination total
        from app.api.v1.endpoints.system_telemetry import list_user_bug_reports
        from app.models.admin_user import AdminUser

        admin_dummy = AdminUser(id=1, username="superadmin", role="super_admin", telegram_id=843508714)
        list_res = await list_user_bug_reports(
            type_filter="all",
            status_filter="all",
            limit=5,
            offset=0,
            db=session,
            admin=admin_dummy
        )
        assert "total" in list_res, "Expected 'total' in list_user_bug_reports response"
        assert list_res["total"] >= 1, "Expected total >= 1"
        print(f"✓ Pagination Telemetry verified: returned total={list_res['total']}, count={list_res['count']}")

        # Cleanup test data
        stmt_del_rep = select(UserBugReport).where(UserBugReport.id == report_id)
        res_del_rep = await session.execute(stmt_del_rep)
        rep_to_del = res_del_rep.scalar_one_or_none()
        if rep_to_del:
            await session.delete(rep_to_del)
        await session.delete(user)
        await session.commit()
        print("✓ Test records cleaned up successfully.")

    print("\nALL PHASE 4 TESTS PASSED WITH 100% SUCCESS! 🚀")

if __name__ == "__main__":
    asyncio.run(test_phase4_concurrency_and_telemetry())
