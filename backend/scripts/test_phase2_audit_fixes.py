import asyncio
import os
import sys
from datetime import datetime, timedelta
from unittest.mock import AsyncMock, patch, MagicMock

# Path setup
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from aiogram.types import Message, Document, PhotoSize
from app.db.session import AsyncSessionLocal
from app.models.user_bug_report import UserFeedback
from app.models.user import User
from app.bot.handlers.bug_report import (
    start_suggestion_direct,
    start_complaint_direct,
    start_bug_direct,
    process_document_screenshot_submission,
    process_text_during_screenshot,
    _notify_rate_limit,
    FeedbackStates
)
from app.bot.handlers.admin_feedback import (
    handle_process_admin_reply,
    AdminReplyStates
)


async def test_phase2():
    print("=" * 60)
    print("PHASE 2 VERIFICATION: Bot FSM, Document Photos & Direct Rate Limit")
    print("=" * 60)

    test_tg_id = 9988775566

    # 1. Test Direct Commands Rate-Limit Explanations
    print("\n[1/4] Verifying Direct Commands Rate-Limit Messages...")
    mock_msg = AsyncMock(spec=Message)
    mock_msg.from_user = MagicMock()
    mock_msg.from_user.id = test_tg_id
    mock_msg.answer = AsyncMock()

    mock_state = AsyncMock()

    # Mock _check_rate_limit to True
    with patch("app.bot.handlers.bug_report._check_rate_limit", new_callable=AsyncMock) as mock_limit:
        mock_limit.return_value = True

        # Test /taklif
        await start_suggestion_direct(mock_msg, mock_state)
        assert mock_msg.answer.called
        sent_text = mock_msg.answer.call_args[0][0]
        assert "Limitga yetdingiz" in sent_text
        print("  ✓ /taklif shows clear limit notice to user instead of silent drop!")

        # Test /shikoyat
        mock_msg.answer.reset_mock()
        await start_complaint_direct(mock_msg, mock_state)
        assert mock_msg.answer.called
        sent_text = mock_msg.answer.call_args[0][0]
        assert "Limitga yetdingiz" in sent_text
        print("  ✓ /shikoyat shows clear limit notice to user!")

        # Test /bug
        mock_msg.answer.reset_mock()
        await start_bug_direct(mock_msg, mock_state)
        assert mock_msg.answer.called
        sent_text = mock_msg.answer.call_args[0][0]
        assert "Limitga yetdingiz" in sent_text
        print("  ✓ /bug shows clear limit notice to user!")

    # 2. Test Document Screenshot Upload
    print("\n[2/4] Verifying Document (PNG/JPG file) Screenshot Upload...")
    mock_doc_img = MagicMock(spec=Document)
    mock_doc_img.file_id = "doc_img_file_789"
    mock_doc_img.mime_type = "image/png"
    mock_doc_img.file_name = "game_screen.png"

    mock_msg_doc = AsyncMock(spec=Message)
    mock_msg_doc.from_user = MagicMock()
    mock_msg_doc.from_user.id = test_tg_id
    mock_msg_doc.from_user.username = "doc_player"
    mock_msg_doc.from_user.first_name = "DocPlayer"
    mock_msg_doc.document = mock_doc_img
    mock_msg_doc.answer = AsyncMock()

    mock_state_doc = AsyncMock()
    mock_state_doc.get_data.return_value = {
        "report_type": "bug",
        "category": "wheel",
        "description": "Baraban rasmi fayl qilib yuborildi"
    }

    mock_bot = AsyncMock()
    mock_bot.send_message.return_value = True

    with patch("app.bot.handlers.bug_report.finalize_and_save_feedback", new_callable=AsyncMock) as mock_finalize:
        await process_document_screenshot_submission(mock_msg_doc, mock_state_doc, mock_bot)
        assert mock_finalize.called
        call_kwargs = mock_finalize.call_args[1]
        assert call_kwargs["photo_file_id"] == "doc_img_file_789"
        print("  ✓ Image document (PNG) accepted and forwarded to finalize as photo_file_id!")

    # Test non-image document rejection
    mock_doc_zip = MagicMock(spec=Document)
    mock_doc_zip.file_id = "zip_file_000"
    mock_doc_zip.mime_type = "application/zip"
    mock_doc_zip.file_name = "archive.zip"
    mock_msg_doc.document = mock_doc_zip
    mock_msg_doc.answer.reset_mock()

    with patch("app.bot.handlers.bug_report.finalize_and_save_feedback", new_callable=AsyncMock) as mock_finalize:
        await process_document_screenshot_submission(mock_msg_doc, mock_state_doc, mock_bot)
        assert not mock_finalize.called, "Non-image document must NOT be finalized!"
        assert mock_msg_doc.answer.called
        warn_text = mock_msg_doc.answer.call_args[0][0]
        assert "faqat rasm yoki skrinshot" in warn_text
        print("  ✓ Non-image document rejected with helpful guidance message!")

    # 3. Test Text Input during Screenshot Step
    print("\n[3/4] Verifying Graceful Text Input during Screenshot Step...")
    mock_msg_text = AsyncMock(spec=Message)
    mock_msg_text.from_user = MagicMock()
    mock_msg_text.from_user.id = test_tg_id
    mock_msg_text.from_user.username = "text_player"
    mock_msg_text.from_user.first_name = "TextPlayer"
    mock_msg_text.text = "Menda rasm yo'q, lekin muammo bor"
    mock_msg_text.answer = AsyncMock()

    with patch("app.bot.handlers.bug_report.finalize_and_save_feedback", new_callable=AsyncMock) as mock_finalize:
        await process_text_during_screenshot(mock_msg_text, mock_state_doc, mock_bot)
        assert mock_finalize.called, "Text during screenshot should finalize without getting stuck!"
        call_kwargs = mock_finalize.call_args[1]
        assert call_kwargs["photo_file_id"] is None
        print("  ✓ Text during screenshot step finalizes report gracefully without getting stuck!")

    # 4. Test Admin FSM Command Cancellation
    print("\n[4/4] Verifying Admin FSM Command & State Cancellation...")
    mock_admin_msg = AsyncMock(spec=Message)
    mock_admin_msg.from_user = MagicMock()
    mock_admin_msg.from_user.id = 843508714 # Head Admin
    mock_admin_msg.text = "/admin"
    mock_admin_msg.answer = AsyncMock()

    mock_admin_state = AsyncMock()

    await handle_process_admin_reply(mock_admin_msg, mock_admin_state, mock_bot)
    assert mock_admin_state.clear.called, "Admin state must be cleared when a command is entered!"
    assert mock_admin_msg.answer.called
    admin_notice = mock_admin_msg.answer.call_args[0][0]
    assert "bekor qilindi" in admin_notice
    print("  ✓ Admin typing a command (/admin) safely cancels reply state, preventing corrupt dispatches!")

    print("\n" + "=" * 60)
    print("✅ ALL PHASE 2 AUDIT FIXES VERIFIED AND PASSING (4/4)!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test_phase2())
