import asyncio
import os
import sys
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock
from aiogram.types import Message
from sqlalchemy import select, delete

# Adjust path for backend app imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db.session import engine, AsyncSessionLocal
from app.models.user_bug_report import UserFeedback, UserBugReport
from app.services.bot_menu_service import bot_menu_service, DEFAULT_BOT_MENU
from app.bot.handlers.bug_report import (
    FeedbackStates,
    start_feedback_hub,
    process_type_selection,
    process_category_selection,
    process_description,
    skip_screenshot_submission,
    start_suggestion_direct,
    start_complaint_direct,
    FEEDBACK_BUTTON_TEXTS
)


async def test_feedback_flow():
    print("=" * 60)
    print("PHASE 2 E2E VERIFICATION: Feedback Hub, FSM & Smart Fallback")
    print("=" * 60)

    # 1. Test Bot Menu Keyboard Configuration
    print("[1/5] Testing Bot Menu Service & Keyboards...")
    kb = bot_menu_service.build_main_keyboard(lang="uz", is_admin=False)
    all_btn_texts = [btn.text for row in kb.keyboard for btn in row]
    print(f"  Total buttons in keyboard: {len(all_btn_texts)}")
    print(f"  Buttons: {all_btn_texts}")
    
    assert "📨 Shikoyat & Takliflar" in all_btn_texts, "Feedback button missing from keyboard!"
    action, matched_btn = bot_menu_service.match_action("📨 Shikoyat & Takliflar")
    assert action == "feedback", f"Action match failed: expected 'feedback', got '{action}'"
    print("  ✓ '📨 Shikoyat & Takliflar' button present and matches action 'feedback'!")

    # 2. Test FSM Step 1: Starting Feedback Hub
    print("\n[2/5] Testing FSM Hub Entry Point...")
    mock_user = MagicMock()
    mock_user.id = 843508714
    mock_user.username = "test_player"
    mock_user.first_name = "TestPlayer"

    mock_message = MagicMock()
    mock_message.from_user = mock_user
    mock_message.answer = AsyncMock()

    class FakeFSMContext:
        def __init__(self):
            self.state = None
            self.data = {}
        async def clear(self):
            self.state = None
            self.data = {}
        async def set_state(self, new_state):
            self.state = new_state
        async def get_state(self):
            return self.state
        async def update_data(self, **kwargs):
            self.data.update(kwargs)
        async def get_data(self):
            return self.data

    fsm = FakeFSMContext()
    await start_feedback_hub(mock_message, fsm)
    assert fsm.state == FeedbackStates.choosing_type, f"State mismatch: {fsm.state}"
    print(f"  ✓ State successfully moved to FeedbackStates.choosing_type")
    assert mock_message.answer.called
    print("  ✓ Bot prompted user to choose report type (Taklif / Shikoyat / Bug)")

    # 3. Test FSM Step 2 & 3: Type & Category Selection
    print("\n[3/5] Testing Type Selection & Category Sub-Menu...")
    mock_callback = MagicMock()
    mock_callback.from_user.id = 843508714
    mock_callback.data = "feed_type:suggestion"
    mock_callback.message.edit_text = AsyncMock()
    mock_callback.answer = AsyncMock()

    await process_type_selection(mock_callback, fsm)
    assert fsm.state == FeedbackStates.choosing_category
    assert fsm.data.get("report_type") == "suggestion"
    print(f"  ✓ User selected 'suggestion' -> State moved to choosing_category")

    mock_cat_callback = MagicMock()
    mock_cat_callback.from_user.id = 843508714
    mock_cat_callback.data = "feed_cat:suggestion:gameplay"
    mock_cat_callback.message.edit_text = AsyncMock()
    mock_cat_callback.answer = AsyncMock()

    await process_category_selection(mock_cat_callback, fsm)
    assert fsm.state == FeedbackStates.entering_description
    assert fsm.data.get("category") == "gameplay"
    print(f"  ✓ User selected category 'gameplay' -> State moved to entering_description")

    # 4. Test FSM Step 4 & 5: Description & Final Submission
    print("\n[4/5] Testing Description & Final Submission without photo...")
    desc_msg = MagicMock()
    desc_msg.from_user.id = 843508714
    desc_msg.text = "E2E Test Taklifi: Telegram guruhlarda turnir xabarnomasi chiqarish imkoni qo'shilsin."
    desc_msg.voice = None
    desc_msg.answer = AsyncMock()

    await process_description(desc_msg, fsm)
    assert fsm.state == FeedbackStates.uploading_screenshot
    assert fsm.data.get("description") == desc_msg.text
    print("  ✓ Description recorded -> State moved to uploading_screenshot")

    skip_cb = MagicMock()
    skip_cb.from_user.id = 843508714
    skip_cb.from_user.username = "test_player"
    skip_cb.from_user.first_name = "TestPlayer"
    skip_cb.message.answer = AsyncMock()
    skip_cb.answer = AsyncMock()

    mock_bot = MagicMock()
    mock_bot.send_message = AsyncMock()
    mock_bot.send_photo = AsyncMock()

    await skip_screenshot_submission(skip_cb, fsm, mock_bot)
    print("  ✓ skip_screenshot_submission executed without errors")

    # 5. Verify DB Record & Direct Shortcuts
    print("\n[5/5] Verifying Database Record & Direct Shortcut...")
    created_id = None
    async with AsyncSessionLocal() as session:
        stmt = (
            select(UserFeedback)
            .where(UserFeedback.telegram_id == 843508714)
            .order_by(UserFeedback.id.desc())
        )
        res = await session.execute(stmt)
        record = res.scalars().first()
        assert record is not None, "Record not found in DB!"
        assert record.report_type == "suggestion", f"Expected 'suggestion', got '{record.report_type}'"
        assert record.category == "gameplay", f"Expected 'gameplay', got '{record.category}'"
        assert record.status == "pending"
        created_id = record.id
        print(f"  ✓ Database verified: Record #{record.id} stored with report_type='{record.report_type}', category='{record.category}'")

        # Clean up test record
        await session.execute(delete(UserFeedback).where(UserFeedback.id == created_id))
        await session.commit()
        print(f"  ✓ Cleaned up test record #{created_id}")

    # Test direct shortcut /shikoyat
    fsm_shikoyat = FakeFSMContext()
    shikoyat_msg = MagicMock()
    shikoyat_msg.from_user = mock_user
    shikoyat_msg.answer = AsyncMock()
    await start_complaint_direct(shikoyat_msg, fsm_shikoyat)
    assert fsm_shikoyat.state == FeedbackStates.choosing_category
    assert fsm_shikoyat.data.get("report_type") == "complaint"
    print("  ✓ Direct command /shikoyat immediately set report_type='complaint'")

    print("\n" + "=" * 60)
    print("✅ ALL PHASE 2 TESTS PASSED (5/5): UI, FSM & DB 100% VERIFIED!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test_feedback_flow())
