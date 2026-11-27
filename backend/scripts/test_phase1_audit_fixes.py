import asyncio
import html
import os
import sys
from datetime import datetime
from unittest.mock import AsyncMock, patch, MagicMock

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
    stream_bug_report_media,
    BugReportReplyRequest,
    BugReportStatusUpdateRequest
)
from app.bot.handlers.bug_report import finalize_and_save_feedback, HEAD_ADMIN_TELEGRAM_ID


async def test_phase1():
    print("=" * 60)
    print("PHASE 1 VERIFICATION: HTML Sanitization, Voice Note & Media Proxy")
    print("=" * 60)

    test_tg_id = 9988773344
    test_report_id = None

    async with AsyncSessionLocal() as session:
        # 1. Test Model and DB Schema for voice_file_id
        print("\n[1/4] Verifying voice_file_id column in database...")
        from sqlalchemy import select, delete

        fb = UserFeedback(
            telegram_id=test_tg_id,
            report_type="complaint",
            category="Akkaunt",
            description="[🎙️ Ovozli xabar / Voice note - duration 15s]",
            voice_file_id="voice_file_abc123_xyz",
            screenshot_file_id="photo_file_test456",
            status="pending"
        )
        session.add(fb)
        await session.commit()
        await session.refresh(fb)
        test_report_id = fb.id

        assert fb.voice_file_id == "voice_file_abc123_xyz"
        print(f"  ✓ Created feedback #{test_report_id} with voice_file_id={fb.voice_file_id}")

        mock_admin = AdminUser(id=1, username="head_admin", telegram_id=843508714)

        # 2. Test list_user_bug_reports enriched media URLs
        print("\n[2/4] Verifying list_user_bug_reports media URLs resolution...")
        res_list = await list_user_bug_reports(
            type_filter="complaint",
            status_filter="pending",
            limit=10,
            offset=0,
            db=session,
            admin=mock_admin
        )
        item = next((it for it in res_list["items"] if it["id"] == test_report_id), None)
        assert item is not None, "Report must be in returned list"
        assert item["has_voice"] is True, "has_voice must be True"
        assert item["has_screenshot"] is True, "has_screenshot must be True"
        assert item["voice_url"] == f"/system/bug-reports/{test_report_id}/media/voice"
        assert item["screenshot_url"] == f"/system/bug-reports/{test_report_id}/media/screenshot"
        print(f"  ✓ Secure relative proxy URLs resolved without exposing bot token:")
        print(f"    - voice_url: {item['voice_url']}")
        print(f"    - screenshot_url: {item['screenshot_url']}")

        # 3. Test HTML sanitization on reply & status update
        print("\n[3/4] Verifying HTML sanitization against Telegram entity parsing errors...")
        dangerous_input = "Salom! Sizning <taklifingiz> & <shikoyatingiz> <b>qabul qilindi</b>."
        with patch("app.bot.bot.bot.send_message", new_callable=AsyncMock) as mock_send:
            mock_send.return_value = True

            reply_payload = BugReportReplyRequest(
                reply_text=dangerous_input,
                status="in_review"
            )
            res_reply = await reply_to_user_bug_report(
                report_id=test_report_id,
                payload=reply_payload,
                db=session,
                admin=mock_admin
            )
            assert res_reply["success"] is True
            assert mock_send.called
            sent_text = mock_send.call_args[1]["text"]
            # Verify dangerous unescaped tags are escaped
            assert "&lt;taklifingiz&gt;" in sent_text
            assert "&amp;" in sent_text
            assert "<b>FX ARENA MA'MURIYATI JAVOBI</b>" in sent_text
            print("  ✓ Admin reply HTML escaped safely: unescaped tags neutralized!")

            # Verify status update with note escaping
            status_payload = BugReportStatusUpdateRequest(
                status="rejected",
                admin_notes="Noto'g'ri so'rov <script>alert(1)</script>",
                notify_user=True
            )
            res_status = await update_user_bug_report_status(
                report_id=test_report_id,
                payload=status_payload,
                db=session,
                admin=mock_admin
            )
            assert res_status["success"] is True
            status_sent_text = mock_send.call_args[1]["text"]
            assert "&lt;script&gt;" in status_sent_text
            print("  ✓ Admin notes HTML escaped safely in status update DM!")

        # 4. Test Voice Note forwarding to Head Admin
        print("\n[4/4] Verifying Voice Note forwarding to Head Admin...")
        mock_user = MagicMock()
        mock_user.id = test_tg_id
        mock_user.username = "voice_gamer"
        mock_user.first_name = "VoiceGamer"

        mock_msg = AsyncMock()
        mock_state = AsyncMock()
        mock_state.get_data.return_value = {
            "report_type": "bug",
            "category": "features",
            "description": "[🎙️ Ovozli xabar / Voice note - duration 10s]",
            "voice_file_id": "test_voice_id_999"
        }

        with patch("app.bot.bot.bot.send_message", new_callable=AsyncMock) as mock_msg_send, \
             patch("app.bot.bot.bot.send_voice", new_callable=AsyncMock) as mock_voice_send:
            mock_msg_send.return_value = True
            mock_voice_send.return_value = True

            from app.bot.bot import bot
            await finalize_and_save_feedback(
                user=mock_user,
                message_to_reply=mock_msg,
                state=mock_state,
                bot=bot,
                photo_file_id=None
            )

            assert mock_voice_send.called, "bot.send_voice must be called for voice feedback!"
            voice_call_args = mock_voice_send.call_args
            assert voice_call_args[1]["chat_id"] == HEAD_ADMIN_TELEGRAM_ID
            assert voice_call_args[1]["voice"] == "test_voice_id_999"
            print(f"  ✓ Voice note forwarded to Head Admin ({HEAD_ADMIN_TELEGRAM_ID}) via bot.send_voice!")

        # Cleanup
        await session.execute(delete(UserFeedback).where(UserFeedback.telegram_id == test_tg_id))
        await session.execute(delete(User).where(User.telegram_id == test_tg_id))
        await session.commit()
        print("\n  ✓ Test records cleaned up successfully.")

    print("\n" + "=" * 60)
    print("✅ ALL PHASE 1 AUDIT FIXES VERIFIED AND PASSING (4/4)!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test_phase1())
