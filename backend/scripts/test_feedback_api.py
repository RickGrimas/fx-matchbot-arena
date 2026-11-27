import asyncio
import os
import sys
from datetime import datetime
from unittest.mock import AsyncMock, patch

# Path setup
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db.session import AsyncSessionLocal
from app.models.user_bug_report import UserFeedback
from app.models.user import User
from app.models.admin_user import AdminUser
from app.api.v1.endpoints.system_telemetry import (
    list_user_bug_reports,
    reply_to_user_bug_report,
    update_user_bug_report_status,
    grant_bug_bounty_reward,
    BugReportReplyRequest,
    BugReportStatusUpdateRequest,
    BugReportRewardRequest
)


async def test_feedback_api_endpoints():
    print("=" * 60)
    print("PHASE 4 BACKEND VERIFICATION: Support Hub & Feedback REST API")
    print("=" * 60)

    test_tg_id = 9988772211
    test_report_id = None

    async with AsyncSessionLocal() as session:
        # 1. Create test user and feedback
        print("\n[1/5] Setting up test player and feedback in DB...")
        from sqlalchemy import select, delete

        res_u = await session.execute(select(User).where(User.telegram_id == test_tg_id))
        user = res_u.scalar_one_or_none()
        if not user:
            user = User(
                telegram_id=test_tg_id,
                username="support_tester",
                first_name="Tester",
                coins=50,
                bonus_spins=0
            )
            session.add(user)
            await session.commit()
            await session.refresh(user)

        # Create test feedback
        fb = UserFeedback(
            telegram_id=test_tg_id,
            user_id=user.id,
            report_type="suggestion",
            category="Tanga O'yini",
            description="Tanga bosishda maxsus turbo boost qo'shish taklifi",
            status="pending"
        )
        session.add(fb)
        await session.commit()
        await session.refresh(fb)
        test_report_id = fb.id
        print(f"  ✓ Created test suggestion #{test_report_id}")

        mock_admin = AdminUser(id=1, username="head_admin", telegram_id=843508714)

        # 2. Test list_user_bug_reports with type filter
        print("\n[2/5] Testing list_user_bug_reports endpoint...")
        res_list = await list_user_bug_reports(
            type_filter="suggestion",
            status_filter="pending",
            limit=10,
            offset=0,
            db=session,
            admin=mock_admin
        )
        assert res_list["count"] >= 1, "Should find at least 1 suggestion!"
        found = any(it["id"] == test_report_id for it in res_list["items"])
        assert found, f"Report #{test_report_id} must be in returned items!"
        item = next(it for it in res_list["items"] if it["id"] == test_report_id)
        assert item["username"] == "support_tester"
        assert item["report_type"] == "suggestion"
        print(f"  ✓ list_user_bug_reports filtered successfully: found {res_list['count']} suggestions with player intel!")

        # 3. Test reply_to_user_bug_report
        print("\n[3/5] Testing reply_to_user_bug_report endpoint...")
        with patch("app.bot.bot.bot.send_message", new_callable=AsyncMock) as mock_send:
            mock_send.return_value = True
            reply_payload = BugReportReplyRequest(
                reply_text="Taklifingiz ko'rib chiqilmoqda, juda zo'r g'oya!",
                status="in_review"
            )
            res_reply = await reply_to_user_bug_report(
                report_id=test_report_id,
                payload=reply_payload,
                db=session,
                admin=mock_admin
            )
            assert res_reply["success"] is True
            # verify in DB
            await session.refresh(fb)
            assert fb.admin_reply_text == reply_payload.reply_text
            assert fb.status == "in_review"
            print(f"  ✓ Admin reply stored and status set to 'in_review'")

        # 4. Test update_user_bug_report_status
        print("\n[4/5] Testing update_user_bug_report_status endpoint...")
        with patch("app.bot.bot.bot.send_message", new_callable=AsyncMock):
            status_payload = BugReportStatusUpdateRequest(
                status="plan_approved",
                admin_notes="Keyingi sprintga kiritildi",
                notify_user=False
            )
            res_status = await update_user_bug_report_status(
                report_id=test_report_id,
                payload=status_payload,
                db=session,
                admin=mock_admin
            )
            assert res_status["success"] is True
            await session.refresh(fb)
            assert fb.status == "plan_approved"
            print(f"  ✓ Status updated to 'plan_approved' (Roadmap) successfully!")

        # 5. Test grant_bug_bounty_reward
        print("\n[5/5] Testing grant_bug_bounty_reward endpoint...")
        with patch("app.bot.bot.bot.send_message", new_callable=AsyncMock):
            reward_payload = BugReportRewardRequest(
                reward_type="idea_bounty",
                reward_coins=50,
                reward_spins=0,
                admin_notes="Zo'r taklif uchun mukofotlandi"
            )
            res_reward = await grant_bug_bounty_reward(
                report_id=test_report_id,
                payload=reward_payload,
                db=session,
                admin=mock_admin
            )
            assert res_reward["success"] is True
            await session.refresh(user)
            await session.refresh(fb)
            assert user.coins == 100, f"Coins should be 100 (50+50), got {user.coins}"
            assert fb.reward_granted is True
            assert fb.reward_type == "idea_bounty"
            print(f"  ✓ Idea Bounty (+50 FXC) awarded and verified on User and Feedback models!")

        # Cleanup
        await session.execute(delete(UserFeedback).where(UserFeedback.id == test_report_id))
        await session.execute(delete(User).where(User.telegram_id == test_tg_id))
        await session.commit()
        print("\n  ✓ Test data cleaned up successfully.")

    print("\n" + "=" * 60)
    print("✅ ALL PHASE 4 BACKEND API TESTS PASSED (5/5)!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test_feedback_api_endpoints())
