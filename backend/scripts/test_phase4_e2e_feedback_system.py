"""
Comprehensive E2E Regression Test Suite for User Feedback System:
- Smart Notification Routing (Bugs to Head Admin, Suggestions & Complaints to Secret Room)
- Dynamic Routing Policy API
- Bounty Isolation & Exploitation Prevention
- Duplicate Status & Respectful Notice Dispatch
- Full Database Cleanup
"""
import sys
import os
import asyncio
from unittest.mock import AsyncMock, patch

backend_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if backend_dir not in sys.path:
    sys.path.insert(0, backend_dir)

from sqlalchemy import select, delete
from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.models.user_bug_report import UserFeedback
from app.bot.bot import bot
from app.core.config import settings
from app.bot.handlers.bug_report import finalize_and_save_feedback, HEAD_ADMIN_TELEGRAM_ID
from app.bot.handlers.admin_feedback import (
    get_admin_feedback_keyboard,
    get_reward_options_keyboard,
    get_status_options_keyboard,
    handle_set_report_status,
)
from app.api.v1.endpoints.system_telemetry import (
    BugReportStatusUpdateRequest,
    FeedbackRoutingSettingsRequest,
    get_feedback_routing_settings,
    update_feedback_routing_settings,
    update_user_bug_report_status,
)


async def run_e2e_suite():
    print("=" * 70)
    print("🚀 RUNNING COMPREHENSIVE E2E REGRESSION SUITE: FEEDBACK & NOTIFICATION SYSTEM")
    print("=" * 70)

    TEST_TG_ID = 8877665544

    # Setup test user
    async with AsyncSessionLocal() as session:
        user = User(
            telegram_id=TEST_TG_ID,
            username="e2e_test_user",
            first_name="E2EUser",
            coins=500
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)

    mock_user_obj = AsyncMock()
    mock_user_obj.id = TEST_TG_ID
    mock_user_obj.first_name = "E2EUser"
    mock_user_obj.username = "e2e_test_user"

    created_report_ids = []

    try:
        # STEP 1: Routing Settings API
        print("\n[STEP 1/5] Testing Dynamic Routing Policy API...")
        mock_admin = AsyncMock()
        mock_admin.telegram_id = 843508714

        current_settings = await get_feedback_routing_settings(admin=mock_admin)
        assert current_settings["notify_bugs"] is True
        assert current_settings["notify_suggestions"] is False
        assert current_settings["notify_complaints"] is False
        print("  ✓ Initial routing policy: Bugs=True, Suggestions=False, Complaints=False")

        patch_res = await update_feedback_routing_settings(
            payload=FeedbackRoutingSettingsRequest(notify_suggestions=False),
            admin=mock_admin
        )
        assert patch_res["success"] is True
        print("  ✓ PATCH /system/feedback/routing-settings operational!")

        # STEP 2: Smart Notification Routing
        print("\n[STEP 2/5] Testing Submission Routing Isolation...")

        # A) Submit Suggestion -> Saved to DB, NO admin message
        mock_msg_sug = AsyncMock()
        mock_state_sug = AsyncMock()
        mock_state_sug.get_data.return_value = {
            "report_type": "suggestion",
            "category": "wheel",
            "description": "Barabanga yangi sektor qo'shing",
            "voice_file_id": None
        }

        with patch("app.bot.bot.bot.send_message", new_callable=AsyncMock) as mock_send_msg, \
             patch("app.bot.bot.bot.send_photo", new_callable=AsyncMock):
            mock_send_msg.return_value = True
            await finalize_and_save_feedback(
                user=mock_user_obj,
                message_to_reply=mock_msg_sug,
                state=mock_state_sug,
                bot=bot,
                photo_file_id=None
            )
            admin_calls = [c for c in mock_send_msg.call_args_list if c[1].get("chat_id") == HEAD_ADMIN_TELEGRAM_ID]
            assert len(admin_calls) == 0, "Head Admin was incorrectly messaged for a suggestion!"
            print("  ✓ Suggestion saved to DB without spamming Head Admin's Telegram!")

        # B) Submit Complaint -> Saved to DB, NO admin message
        mock_msg_cmp = AsyncMock()
        mock_state_cmp = AsyncMock()
        mock_state_cmp.get_data.return_value = {
            "report_type": "complaint",
            "category": "balance",
            "description": "Hisobimdan tanga yechildi",
            "voice_file_id": None
        }

        with patch("app.bot.bot.bot.send_message", new_callable=AsyncMock) as mock_send_msg, \
             patch("app.bot.bot.bot.send_photo", new_callable=AsyncMock):
            mock_send_msg.return_value = True
            await finalize_and_save_feedback(
                user=mock_user_obj,
                message_to_reply=mock_msg_cmp,
                state=mock_state_cmp,
                bot=bot,
                photo_file_id=None
            )
            admin_calls = [c for c in mock_send_msg.call_args_list if c[1].get("chat_id") == HEAD_ADMIN_TELEGRAM_ID]
            assert len(admin_calls) == 0, "Head Admin was incorrectly messaged for a complaint!"
            print("  ✓ Complaint saved to DB without spamming Head Admin's Telegram!")

        # C) Submit Bug -> Saved to DB AND Head Admin receives DM alert
        mock_msg_bug = AsyncMock()
        mock_state_bug = AsyncMock()
        mock_state_bug.get_data.return_value = {
            "report_type": "bug",
            "category": "cards",
            "description": "Karta ochishda modal qotib qoldi",
            "voice_file_id": "voice_file_12345"
        }

        with patch("app.bot.bot.bot.send_message", new_callable=AsyncMock) as mock_send_msg, \
             patch("app.bot.bot.bot.send_voice", new_callable=AsyncMock) as mock_send_voice:
            mock_send_msg.return_value = True
            mock_send_voice.return_value = True
            await finalize_and_save_feedback(
                user=mock_user_obj,
                message_to_reply=mock_msg_bug,
                state=mock_state_bug,
                bot=bot,
                photo_file_id=None
            )
            admin_calls = [c for c in mock_send_msg.call_args_list if c[1].get("chat_id") == HEAD_ADMIN_TELEGRAM_ID]
            assert len(admin_calls) == 1, "Head Admin should have received DM alert for bug!"
            assert mock_send_voice.called, "Head Admin should have received voice note for bug!"
            print("  ✓ Technical Bug forwarded immediately to Head Admin (843508714) with voice note!")

        # Find created reports
        async with AsyncSessionLocal() as session:
            res = await session.execute(
                select(UserFeedback).where(UserFeedback.telegram_id == TEST_TG_ID).order_by(UserFeedback.id)
            )
            reps = res.scalars().all()
            rep_map = {r.report_type: r.id for r in reps}

        rep_id_cmp = rep_map.get("complaint")
        rep_id_bug = rep_map.get("bug")
        assert rep_id_cmp and rep_id_bug

        # STEP 3: Incentive & Bounty Hardening
        print("\n[STEP 3/5] Testing Incentive & Bounty Isolation...")
        kb_complaint = get_admin_feedback_keyboard(rep_id_cmp, report_type="complaint")
        btn_texts = [btn.text for row in kb_complaint.inline_keyboard for btn in row]
        assert not any("Mukofot" in text for text in btn_texts), "Complaint must NOT have reward button!"
        print("  ✓ Complaint report keyboard completely omits reward button!")

        # Test bug reward presets
        kb_reward_bug = get_reward_options_keyboard(rep_id_bug, report_type="bug")
        bug_presets = [btn.callback_data for row in kb_reward_bug.inline_keyboard for btn in row]
        assert any("bug_100_1" in cb for cb in bug_presets)
        assert not any("idea_50_0" in cb for cb in bug_presets)
        print("  ✓ Bug reports isolated to Bug Bounty and Special Reward only!")

        # STEP 4: Duplicate Status & Respectful Notice
        print("\n[STEP 4/5] Testing Duplicate Status & Player Notice...")
        status_kb = get_status_options_keyboard(rep_id_bug)
        assert any("duplicate" in btn.callback_data for row in status_kb.inline_keyboard for btn in row)

        mock_cb = AsyncMock()
        mock_cb.from_user.id = 843508714
        mock_cb.data = f"adm_feed_set_status:{rep_id_bug}:duplicate"
        mock_dm_bot = AsyncMock()

        await handle_set_report_status(mock_cb, mock_dm_bot)
        assert mock_dm_bot.send_message.called
        player_msg = mock_dm_bot.send_message.call_args[1]
        assert player_msg["chat_id"] == TEST_TG_ID
        assert "allaqachon ma'lum qilingan" in player_msg["text"]
        print("  ✓ Setting status to 'duplicate' dispatched polite notice to reporter!")

        # STEP 5: Verification of DB State
        print("\n[STEP 5/5] Verifying Final Database Integrity...")
        async with AsyncSessionLocal() as session:
            res = await session.execute(select(UserFeedback).where(UserFeedback.id == rep_id_bug))
            final_rep = res.scalar_one_or_none()
            assert final_rep.status == "duplicate"
            print("  ✓ Final DB status is 'duplicate'!")

    finally:
        # Cleanup
        async with AsyncSessionLocal() as session:
            await session.execute(delete(UserFeedback).where(UserFeedback.telegram_id == TEST_TG_ID))
            await session.execute(delete(User).where(User.telegram_id == TEST_TG_ID))
            await session.commit()
        print("  ✓ All test fixtures thoroughly purged from Supabase.")

    print("\n" + "=" * 70)
    print("🎉 FULL E2E REGRESSION SUITE PASSED 100% WITH ZERO ERRORS!")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(run_e2e_suite())
