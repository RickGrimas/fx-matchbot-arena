import asyncio
import os
import sys
from unittest.mock import AsyncMock, patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.bot.handlers.admin_feedback import (
    get_admin_feedback_keyboard,
    get_reward_options_keyboard
)
from app.services.telemetry_service import telemetry_service
from app.db.session import AsyncSessionLocal
from app.models.user_bug_report import UserBugReport
from app.models.user import User


async def test_reward_hardening():
    print("=" * 65)
    print("TEST: PHASE 2 REWARD LOGIC HARDENING")
    print("=" * 65)

    # 1. Test Complaint Keyboard: MUST NOT have reward button
    print("\n[1/4] Verifying Admin Keyboard for 'complaint'...")
    complaint_kb = get_admin_feedback_keyboard(report_id=101, report_type="complaint", reward_granted=False)
    all_complaint_buttons = [btn for row in complaint_kb.inline_keyboard for btn in row]
    has_reward_btn = any("adm_feed_reward_menu" in btn.callback_data or "Mukofot" in btn.text for btn in all_complaint_buttons)
    assert not has_reward_btn, "Complaint keyboard MUST NOT contain reward button!"
    print("  ✓ Complaint keyboard has NO reward button (Exploitation risk closed)!")

    # 2. Test Bug & Suggestion Keyboard: MUST have reward button
    print("\n[2/4] Verifying Admin Keyboard for 'bug' and 'suggestion'...")
    bug_kb = get_admin_feedback_keyboard(report_id=102, report_type="bug", reward_granted=False)
    has_bug_reward = any("adm_feed_reward_menu" in btn.callback_data for row in bug_kb.inline_keyboard for btn in row)
    assert has_bug_reward, "Bug keyboard must contain reward button!"

    sugg_kb = get_admin_feedback_keyboard(report_id=103, report_type="suggestion", reward_granted=False)
    has_sugg_reward = any("adm_feed_reward_menu" in btn.callback_data for row in sugg_kb.inline_keyboard for btn in row)
    assert has_sugg_reward, "Suggestion keyboard must contain reward button!"
    print("  ✓ Both 'bug' and 'suggestion' keyboards correctly show reward button!")

    # 3. Test Reward Submenu Presets Filtering
    print("\n[3/4] Verifying Reward Submenu Presets Isolation...")
    bug_reward_kb = get_reward_options_keyboard(report_id=102, report_type="bug")
    bug_btn_texts = [btn.text for row in bug_reward_kb.inline_keyboard for btn in row]
    assert any("Bug Bounty" in t for t in bug_btn_texts), "Bug reward submenu must have Bug Bounty"
    assert not any("Idea Bounty" in t for t in bug_btn_texts), "Bug reward submenu must NOT have Idea Bounty"

    sugg_reward_kb = get_reward_options_keyboard(report_id=103, report_type="suggestion")
    sugg_btn_texts = [btn.text for row in sugg_reward_kb.inline_keyboard for btn in row]
    assert any("Idea Bounty" in t for t in sugg_btn_texts), "Suggestion reward submenu must have Idea Bounty"
    assert not any("Bug Bounty" in t for t in sugg_btn_texts), "Suggestion reward submenu must NOT have Bug Bounty"
    print("  ✓ Reward options submenu strictly isolates Bug Bounty vs Idea Bounty!")

    # 4. Test Notification Message on Complaint (Compensation vs Bounty)
    print("\n[4/4] Verifying Notification Messaging on Complaint...")
    test_user_id = 9922334455
    async with AsyncSessionLocal() as session:
        # Create test user
        user = User(
            telegram_id=test_user_id,
            username="complaint_player",
            first_name="ComplaintPlayer",
            coins=500,
            bonus_spins=1
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)

        # Create complaint report
        rep = UserBugReport(
            telegram_id=test_user_id,
            report_type="complaint",
            category="balance",
            description="Tanga yechildi, lekin spin aylanmadi",
            status="pending",
            reward_granted=False
        )
        session.add(rep)
        await session.commit()
        await session.refresh(rep)
        report_id = rep.id

    mock_bot = AsyncMock()
    mock_bot.send_message.return_value = True

    # Award compensation
    res = await telemetry_service.reward_bug_reporter(
        report_id=report_id,
        reward_coins=50,
        reward_spins=0,
        reward_type="compensation",
        admin_notes="Texnik adashuv kompensatsiyasi",
        bot=mock_bot
    )

    assert res["success"] is True
    assert mock_bot.send_message.called
    sent_text = mock_bot.send_message.call_args[1]["text"]
    assert "KOMPENSATSIYA" in sent_text, "Player must receive Kompensatsiya title!"
    assert "BUG BOUNTY" not in sent_text, "Player must NOT receive Bug Bounty title for a complaint!"
    print("  ✓ Player received respectful Kompensatsiya message instead of misplaced Bug Bounty!")

    # Cleanup
    from sqlalchemy import delete
    async with AsyncSessionLocal() as session:
        await session.execute(delete(UserBugReport).where(UserBugReport.telegram_id == test_user_id))
        await session.execute(delete(User).where(User.telegram_id == test_user_id))
        await session.commit()
        print("\n  ✓ Test records cleaned up successfully.")

    print("\n" + "=" * 65)
    print("✅ PHASE 2 REWARD HARDENING VERIFIED AND PASSED 100%!")
    print("=" * 65)


if __name__ == "__main__":
    asyncio.run(test_reward_hardening())
