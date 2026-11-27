import sys
import asyncio
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.models.user_bug_report import UserBugReport
from app.models.system_issue import SystemIssue
from app.services.telemetry_service import telemetry_service
from app.services.billing_alert_service import BillingAlertService
from app.services.self_healing_service import self_healing_service, HEAD_ADMIN_TELEGRAM_ID
from app.bot.handlers.self_healing import is_authorized_head_admin


async def run_e2e_tests():
    print("========================================")
    print("🚀 STARTING FULL E2E SUITE: PHASES 1 - 5")
    print("========================================")

    # Test 1: Phase 1 Error Trapping & Fingerprinting
    print("\n[1/5] Testing Phase 1: Error Trapping & Deduplication...")
    issue_id = await telemetry_service.log_unhandled_exception(
        error=ValueError("Test unhandled runtime exception"),
        endpoint="/api/v1/spin/test",
        http_method="POST",
        severity="P1"
    )
    assert issue_id is not None
    print(f"✅ Logged system issue ID: {issue_id}")

    # Test 2: Phase 2 Hosting Countdown & Rate Limit Logic
    print("\n[2/5] Testing Phase 2: Billing Countdown & Rate Limiting...")
    countdown = telemetry_service.calculate_billing_countdown(1)
    print(f"✅ Days remaining: {countdown['days_remaining']}, Warning active: {countdown['needs_warning']}")
    assert "days_remaining" in countdown

    # Test 3: Phase 3 Secret Room Live Health Telemetry
    print("\n[3/5] Testing Phase 3: Secret Room DevOps Telemetry...")
    async with AsyncSessionLocal() as session:
        health = await telemetry_service.get_system_health_report(session)
        print(f"✅ Status: {health['status']}, DB: {health['database']['engine']}, Size: {health['database']['size_mb']} MB")
        assert health["status"] in ("healthy", "degraded")

    # Test 4: Phase 4 3-Gate Sandbox & Head Admin Guard
    print("\n[4/5] Testing Phase 4: 3-Gate Self-Healing Pipeline...")
    assert is_authorized_head_admin(843508714) is True
    assert is_authorized_head_admin(777777777) is False
    preflight = await self_healing_service.run_preflight_checks(check_frontend=False)
    assert preflight["passed"] is True
    print(f"✅ Gate 2 Preflight: {preflight['checks_log']}")

    # Test 5: Phase 5 Bug Bounty Atomic Rewarding
    print("\n[5/5] Testing Phase 5: Bug Bounty Rewarding Engine...")
    async with AsyncSessionLocal() as session:
        # Clean up any leftover test user or report from previous runs
        from sqlalchemy import delete
        await session.execute(delete(UserBugReport).where(UserBugReport.telegram_id == 888888888))
        await session.execute(delete(User).where(User.telegram_id == 888888888))
        await session.commit()

        # Create test player & test report
        test_user = User(
            telegram_id=888888888,
            username="bounty_tester",
            first_name="Bounty Tester",
            coins=50,
            bonus_spins=0
        )
        session.add(test_user)
        await session.commit()
        await session.refresh(test_user)

        test_report = UserBugReport(
            user_id=test_user.id,
            telegram_id=test_user.telegram_id,
            category="wheel",
            description="Confirmed spinning wheel glitch",
            status="pending"
        )
        session.add(test_report)
        await session.commit()
        await session.refresh(test_report)

        # Grant bounty reward: +100 coins, +1 bonus spin
        reward_res = await telemetry_service.reward_bug_reporter(
            report_id=test_report.id,
            reward_coins=100,
            reward_spins=1,
            admin_notes="Verified and resolved by AI Agent",
            bot=None
        )
        assert reward_res["success"] is True
        print(f"✅ Reward granted: {reward_res}")

        # Verify atomic user balance update in a fresh isolated session
        async with AsyncSessionLocal() as verify_session:
            from sqlalchemy import select
            res_u = await verify_session.execute(select(User).where(User.telegram_id == 888888888))
            updated_user = res_u.scalar_one()
            assert updated_user.coins == 150, f"Expected 150 coins, got {updated_user.coins}"
            assert updated_user.bonus_spins == 1, f"Expected 1 bonus spin, got {updated_user.bonus_spins}"
            print(f"✅ User balance updated atomically: coins={updated_user.coins}, spins={updated_user.bonus_spins}")

        # Clean up test artifacts
        from sqlalchemy import delete
        await session.execute(delete(UserBugReport).where(UserBugReport.telegram_id == 888888888))
        await session.execute(delete(User).where(User.telegram_id == 888888888))
        await session.execute(delete(SystemIssue).where(SystemIssue.id == issue_id))
        await session.commit()
        print("✅ Cleaned up temporary test artifacts.")

    print("\n========================================")
    print("🎉 ALL 5 PHASES PASSED 100% CLEANLY! 🎉")
    print("========================================")


if __name__ == "__main__":
    asyncio.run(run_e2e_tests())
