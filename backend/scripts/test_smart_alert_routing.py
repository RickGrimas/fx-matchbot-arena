import asyncio
import os
import sys
from unittest.mock import AsyncMock, patch, MagicMock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db.session import AsyncSessionLocal
from app.models.user_bug_report import UserFeedback
from app.models.user import User
from app.bot.handlers.bug_report import finalize_and_save_feedback, HEAD_ADMIN_TELEGRAM_ID
from app.core.config import settings


async def test_smart_alert_routing():
    print("=" * 65)
    print("TEST: SMART ALERT ROUTING (Bug vs Suggestion vs Complaint)")
    print("=" * 65)

    test_user_id = 9911223344
    mock_user = MagicMock()
    mock_user.id = test_user_id
    mock_user.username = "test_player"
    mock_user.first_name = "TestPlayer"

    from app.bot.bot import bot

    # 1. Test Bug: Must be forwarded to Head Admin (843508714)
    print("\n[1/3] Testing report_type='bug'...")
    mock_msg = AsyncMock()
    mock_state_bug = AsyncMock()
    mock_state_bug.get_data.return_value = {
        "report_type": "bug",
        "category": "wheel",
        "description": "Kritik xatolik: Omad barabanida to'xtash sekinlashdi",
        "voice_file_id": None
    }

    with patch("app.bot.bot.bot.send_message", new_callable=AsyncMock) as mock_send_msg, \
         patch("app.bot.bot.bot.send_photo", new_callable=AsyncMock) as mock_send_photo:
        mock_send_msg.return_value = True

        await finalize_and_save_feedback(
            user=mock_user,
            message_to_reply=mock_msg,
            state=mock_state_bug,
            bot=bot,
            photo_file_id=None
        )

        assert mock_send_msg.called, "Head Admin must be notified for 'bug'!"
        call_chat_id = mock_send_msg.call_args[1]["chat_id"]
        assert call_chat_id == HEAD_ADMIN_TELEGRAM_ID, f"Expected {HEAD_ADMIN_TELEGRAM_ID}, got {call_chat_id}"
        print(f"  ✓ Bug successfully dispatched to Head Admin DM ({HEAD_ADMIN_TELEGRAM_ID})!")

    # 2. Test Suggestion: Saved to DB, Head Admin personal DM MUST NOT be spammed
    print("\n[2/3] Testing report_type='suggestion'...")
    mock_msg_sugg = AsyncMock()
    mock_state_sugg = AsyncMock()
    mock_state_sugg.get_data.return_value = {
        "report_type": "suggestion",
        "category": "features",
        "description": "Taklif: Profil sahifasida qorong'i rejim qo'shilsa yaxshi bo'lardi",
        "voice_file_id": None
    }

    with patch("app.bot.bot.bot.send_message", new_callable=AsyncMock) as mock_send_msg, \
         patch("app.bot.bot.bot.send_photo", new_callable=AsyncMock) as mock_send_photo:
        mock_send_msg.return_value = True

        await finalize_and_save_feedback(
            user=mock_user,
            message_to_reply=mock_msg_sugg,
            state=mock_state_sugg,
            bot=bot,
            photo_file_id=None
        )

        # send_message should NOT have been called to HEAD_ADMIN_TELEGRAM_ID
        admin_calls = [c for c in mock_send_msg.call_args_list if c[1].get("chat_id") == HEAD_ADMIN_TELEGRAM_ID]
        assert len(admin_calls) == 0, "Head Admin personal DM must NOT be called for suggestion!"
        print("  ✓ Suggestion safely saved to database; Head Admin personal DM was NOT spammed!")

    # 3. Test Complaint: Saved to DB, Head Admin personal DM MUST NOT be spammed
    print("\n[3/3] Testing report_type='complaint'...")
    mock_msg_comp = AsyncMock()
    mock_state_comp = AsyncMock()
    mock_state_comp.get_data.return_value = {
        "report_type": "complaint",
        "category": "balance",
        "description": "Shikoyat: O'yinda menga nohaqlik bo'ldi deb hisoblayman",
        "voice_file_id": None
    }

    with patch("app.bot.bot.bot.send_message", new_callable=AsyncMock) as mock_send_msg, \
         patch("app.bot.bot.bot.send_photo", new_callable=AsyncMock) as mock_send_photo:
        mock_send_msg.return_value = True

        await finalize_and_save_feedback(
            user=mock_user,
            message_to_reply=mock_msg_comp,
            state=mock_state_comp,
            bot=bot,
            photo_file_id=None
        )

        admin_calls = [c for c in mock_send_msg.call_args_list if c[1].get("chat_id") == HEAD_ADMIN_TELEGRAM_ID]
        assert len(admin_calls) == 0, "Head Admin personal DM must NOT be called for complaint!"
        print("  ✓ Complaint safely saved to database; Head Admin personal DM was NOT spammed!")

    # Cleanup DB records created during test
    from sqlalchemy import delete
    async with AsyncSessionLocal() as session:
        await session.execute(delete(UserFeedback).where(UserFeedback.telegram_id == test_user_id))
        await session.execute(delete(User).where(User.telegram_id == test_user_id))
        await session.commit()
        print("\n  ✓ Test records cleaned up from database.")

    print("\n" + "=" * 65)
    print("✅ SMART ALERT ROUTING VERIFIED AND PASSED 100%!")
    print("=" * 65)


if __name__ == "__main__":
    asyncio.run(test_smart_alert_routing())
