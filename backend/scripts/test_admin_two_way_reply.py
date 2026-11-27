import asyncio
import os
import sys
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock
from sqlalchemy import select, delete

# Adjust path for backend app imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.db.session import engine, AsyncSessionLocal
from app.models.user_bug_report import UserFeedback
from app.models.user import User
from app.bot.handlers.admin_feedback import (
    AdminReplyStates,
    is_authorized_admin,
    handle_start_admin_reply,
    handle_process_admin_reply,
    handle_grant_reward,
    handle_set_report_status,
    get_admin_feedback_keyboard,
    HEAD_ADMIN_TELEGRAM_ID
)


async def test_admin_cockpit():
    print("=" * 60)
    print("PHASE 3 E2E VERIFICATION: Admin Two-Way Reply & Bounty Cockpit")
    print("=" * 60)

    # 1. Test Authorization Check
    print("[1/5] Testing Admin Authorization...")
    assert is_authorized_admin(843508714) is True, "Head Admin 843508714 must be authorized!"
    assert is_authorized_admin(123456789) is True, "Dev admin 123456789 must be authorized!"
    assert is_authorized_admin(999999999) is False, "Random user 999999999 must NOT be authorized!"
    print("  ✓ Authorization logic: Head Admin (843508714) passed, unauthorized users blocked!")

    # 2. Setup Test Player and Feedback in DB
    print("\n[2/5] Creating Test Player & Feedback in DB...")
    test_player_tg_id = 9988771122
    report_id = None
    async with AsyncSessionLocal() as session:
        # Create or update test player
        res_u = await session.execute(select(User).where(User.telegram_id == test_player_tg_id))
        test_player = res_u.scalar_one_or_none()
        if not test_player:
            test_player = User(
                telegram_id=test_player_tg_id,
                username="test_gamer",
                first_name="Gamer",
                coins=100,
                lifetime_coins=100,
                bonus_spins=0
            )
            session.add(test_player)
            await session.commit()
            await session.refresh(test_player)
        else:
            test_player.coins = 100
            test_player.bonus_spins = 0
            await session.commit()

        # Create fresh test feedback (Suggestion)
        feedback = UserFeedback(
            telegram_id=test_player_tg_id,
            user_id=test_player.id,
            report_type="suggestion",
            category="gameplay",
            description="Tashabbus: Telegram mini appda har haftalik topshiriqlar qo'shilsin.",
            status="pending",
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        session.add(feedback)
        await session.commit()
        await session.refresh(feedback)
        report_id = feedback.id
        print(f"  ✓ Created test feedback #{report_id} (type='suggestion') for player {test_player_tg_id}")

    # 3. Test Two-Way Reply Flow
    print("\n[3/5] Testing Two-Way Reply Flow (Admin -> User)...")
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
    
    # Simulate clicking '✍️ Javob Yozish'
    mock_reply_cb = MagicMock()
    mock_reply_cb.from_user.id = HEAD_ADMIN_TELEGRAM_ID
    mock_reply_cb.data = f"adm_feed_reply:{report_id}"
    mock_reply_cb.message.answer = AsyncMock()
    mock_reply_cb.answer = AsyncMock()

    await handle_start_admin_reply(mock_reply_cb, fsm)
    assert fsm.state == AdminReplyStates.entering_reply_text
    assert fsm.data.get("reply_report_id") == report_id
    print("  ✓ Admin clicked 'Javob Yozish' -> FSM state: entering_reply_text")

    # Simulate Admin typing reply text
    admin_msg = MagicMock()
    admin_msg.from_user.id = HEAD_ADMIN_TELEGRAM_ID
    admin_msg.text = "Ajoyib taklif! Biz uni kelgusi yangilanish rejasiga kiritdik."
    admin_msg.answer = AsyncMock()

    mock_bot = MagicMock()
    mock_bot.send_message = AsyncMock()

    await handle_process_admin_reply(admin_msg, fsm, mock_bot)
    assert fsm.state is None
    print("  ✓ Admin reply submitted and FSM state cleared")

    # Verify mock_bot delivered message to player
    assert mock_bot.send_message.called, "Bot must deliver message to player!"
    call_args = mock_bot.send_message.call_args[1]
    assert call_args["chat_id"] == test_player_tg_id
    assert "Ajoyib taklif!" in call_args["text"]
    print(f"  ✓ Official DM verified sent to player {test_player_tg_id} with admin text")

    # Verify DB update
    async with AsyncSessionLocal() as session:
        stmt = select(UserFeedback).where(UserFeedback.id == report_id)
        res = await session.execute(stmt)
        updated_f = res.scalar_one()
        assert updated_f.admin_reply_text == admin_msg.text
        assert updated_f.admin_replied_by == HEAD_ADMIN_TELEGRAM_ID
        assert updated_f.replied_at is not None
        assert updated_f.status == "in_review"
        print(f"  ✓ DB record updated: admin_reply_text='{updated_f.admin_reply_text[:30]}...', status='in_review'")

    # 4. Test Bounty / Reward Flow (Idea Bounty: +50 FXC)
    print("\n[4/5] Testing Bounty / Reward Flow...")
    grant_cb = MagicMock()
    grant_cb.from_user.id = HEAD_ADMIN_TELEGRAM_ID
    grant_cb.data = f"adm_feed_grant:{report_id}:idea_50_0"
    grant_cb.answer = AsyncMock()
    grant_cb.message.edit_reply_markup = AsyncMock()

    mock_bot_bounty = MagicMock()
    mock_bot_bounty.send_message = AsyncMock()

    await handle_grant_reward(grant_cb, mock_bot_bounty)
    print("  ✓ handle_grant_reward executed")

    # Verify user balance incremented
    async with AsyncSessionLocal() as session:
        stmt_u = select(User).where(User.telegram_id == test_player_tg_id)
        res_u = await session.execute(stmt_u)
        user_db = res_u.scalar_one()
        assert user_db.coins == 150, f"Expected 150 coins, got {user_db.coins}"
        assert user_db.lifetime_coins == 150
        print(f"  ✓ Player balance atomically incremented to {user_db.coins} FXC (+50 Idea Bounty)")

        stmt_f = select(UserFeedback).where(UserFeedback.id == report_id)
        res_f = await session.execute(stmt_f)
        rep_db = res_f.scalar_one()
        assert rep_db.reward_granted is True
        assert rep_db.reward_type == "idea_bounty"
        assert rep_db.reward_coins == 50
        assert rep_db.status == "resolved"
        print(f"  ✓ Report #{report_id} status='resolved', reward_type='idea_bounty'")

    # 5. Test Status Update & Cleanup
    print("\n[5/5] Testing Status Update Flow & Cleanup...")
    status_cb = MagicMock()
    status_cb.from_user.id = HEAD_ADMIN_TELEGRAM_ID
    status_cb.data = f"adm_feed_set_status:{report_id}:plan_approved"
    status_cb.answer = AsyncMock()
    status_cb.message.edit_reply_markup = AsyncMock()

    await handle_set_report_status(status_cb)

    async with AsyncSessionLocal() as session:
        stmt_f2 = select(UserFeedback).where(UserFeedback.id == report_id)
        res_f2 = await session.execute(stmt_f2)
        rep_db2 = res_f2.scalar_one()
        assert rep_db2.status == "plan_approved"
        print("  ✓ Status successfully updated to 'plan_approved' (Roadmap)")

        # Cleanup test records
        await session.execute(delete(UserFeedback).where(UserFeedback.id == report_id))
        await session.execute(delete(User).where(User.telegram_id == test_player_tg_id))
        await session.commit()
        print(f"  ✓ Test records cleaned up successfully.")

    print("\n" + "=" * 60)
    print("✅ ALL PHASE 3 TESTS PASSED (5/5): ADMIN COCKPIT 100% OPERATIONAL!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(test_admin_cockpit())
