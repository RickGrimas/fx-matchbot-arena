import asyncio
import os
import sys

# Ensure backend directory is in path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker

from app.services.secret_cards_service import secret_cards_service
from app.db.session import AsyncSessionLocal, init_db
from app.models.user import User


async def run_tests():
    print("=" * 60)
    print("Starting Secret Cards Lock & Synchronization Tests...")
    print("=" * 60)

    # Initialize DB (will fallback to local SQLite backend/local_fxtdm.db if remote is offline)
    await init_db()

    test_telegram_id = 9989012345

    async with AsyncSessionLocal() as db:
        # Step 1: Check existing state of test user 9989012345
        initial_intel = await secret_cards_service.get_user_stealth_intel(db, test_telegram_id)
        print(f"\n[1] Initial Intel for {test_telegram_id}:")
        print(f"    - Root unlocked_card_ids count: {len(initial_intel.get('unlocked_card_ids', []))}")
        print(f"    - Root is_vip: {initial_intel.get('is_vip')}")
        print(f"    - Root in_game_name: {initial_intel.get('in_game_name')}")
        print(f"    - Root pubg_id: {initial_intel.get('pubg_id')}")
        print(f"    - Root username: {initial_intel.get('username')}")
        print(f"    - Root elo_rating: {initial_intel.get('elo_rating')}")
        print(f"    - Root targeted_drop_card_id: {initial_intel.get('targeted_drop_card_id')}")
        print(f"    - Root total_unlocked: {initial_intel.get('total_unlocked')}")

        assert "unlocked_card_ids" in initial_intel, "Missing unlocked_card_ids at root!"
        assert "unlocked_card_levels" in initial_intel, "Missing unlocked_card_levels at root!"
        assert "active_card_id" in initial_intel, "Missing active_card_id at root!"
        assert "active_card_taps" in initial_intel, "Missing active_card_taps at root!"
        assert "in_game_name" in initial_intel, "Missing in_game_name at root!"
        assert "pubg_id" in initial_intel, "Missing pubg_id at root!"
        assert "username" in initial_intel, "Missing username at root!"
        assert "elo_rating" in initial_intel, "Missing elo_rating at root!"
        assert "targeted_drop_card_id" in initial_intel, "Missing targeted_drop_card_id at root!"
        assert "total_unlocked" in initial_intel, "Missing total_unlocked at root!"
        print(">>> SUCCESS: All root-level intel fields present.")

        # Step 2: Test Relock (all_cards=False, card_ids=[])
        print(f"\n[2] Testing Relock (force_unlock_user_cards with all_cards=False, card_ids=[])...")
        relock_res = await secret_cards_service.force_unlock_user_cards(
            db, test_telegram_id, all_cards=False, card_ids=[]
        )
        print(f"    - relock_res total_unlocked: {relock_res['total_unlocked']}")
        print(f"    - relock_res unlocked_card_ids: {relock_res['unlocked_card_ids']}")
        print(f"    - relock_res unlocked_card_levels: {relock_res['unlocked_card_levels']}")

        assert relock_res["total_unlocked"] == 0, f"Expected 0 unlocked cards, got {relock_res['total_unlocked']}"
        assert relock_res["unlocked_card_ids"] == [], f"Expected empty list, got {relock_res['unlocked_card_ids']}"
        assert relock_res["unlocked_card_levels"] == {}, f"Expected empty levels map, got {relock_res['unlocked_card_levels']}"

        # Verify via get_user_cards_state
        state_after_relock = await secret_cards_service.get_user_cards_state(db, test_telegram_id)
        assert state_after_relock["unlocked_card_ids"] == [], "State in DB not empty after relock!"
        print(">>> SUCCESS: Relock verified. 0 cards unlocked.")

        # Step 3: Test Partial Unlocking (card_ids=[3, 7, 15])
        print(f"\n[3] Testing Partial Unlock (card_ids=[3, 7, 15])...")
        partial_res = await secret_cards_service.force_unlock_user_cards(
            db, test_telegram_id, all_cards=False, card_ids=[3, 7, 15], level=2
        )
        print(f"    - partial_res total_unlocked: {partial_res['total_unlocked']}")
        print(f"    - partial_res unlocked_card_ids: {partial_res['unlocked_card_ids']}")
        print(f"    - partial_res unlocked_card_levels: {partial_res['unlocked_card_levels']}")

        assert partial_res["unlocked_card_ids"] == [3, 7, 15]
        assert set(partial_res["unlocked_card_levels"].keys()) == {"3", "7", "15"}
        print(">>> SUCCESS: Partial unlock verified. Exactly cards [3, 7, 15] unlocked with pruned levels.")

        # Step 4: Test Selective Relocking (removing card 7 -> card_ids=[3, 15])
        print(f"\n[4] Testing Selective Relock / Removal (removing 7 -> card_ids=[3, 15])...")
        selective_res = await secret_cards_service.force_unlock_user_cards(
            db, test_telegram_id, all_cards=False, card_ids=[3, 15]
        )
        assert selective_res["unlocked_card_ids"] == [3, 15]
        assert set(selective_res["unlocked_card_levels"].keys()) == {"3", "15"}
        assert "7" not in selective_res["unlocked_card_levels"], "Card 7 level should be pruned!"
        print(">>> SUCCESS: Selective lock verified. Card 7 removed and its level pruned.")

        # Step 5: Test Force Unlock All Cards (all_cards=True)
        print(f"\n[5] Testing Force Unlock All (all_cards=True)...")
        all_res = await secret_cards_service.force_unlock_user_cards(
            db, test_telegram_id, all_cards=True
        )
        assert all_res["total_unlocked"] >= 25, f"Expected at least 25 cards, got {all_res['total_unlocked']}"
        print(f"    - all_res total_unlocked: {all_res['total_unlocked']}")
        print(">>> SUCCESS: Force unlock all verified.")

        # Step 6: Test VIP Toggle & State Endpoint Sync
        print(f"\n[6] Testing VIP Status Toggle & Synchronization...")
        vip_res = await secret_cards_service.set_user_vip_status(
            db, test_telegram_id, is_vip=True, admin_name="test_runner", reason="Unit test VIP grant"
        )
        assert vip_res["is_vip"] is True

        check_vip = await secret_cards_service.get_user_vip_status(db, test_telegram_id)
        assert check_vip["is_vip"] is True

        # Check stealth intel has is_vip: True
        intel_vip = await secret_cards_service.get_user_stealth_intel(db, test_telegram_id)
        assert intel_vip["is_vip"] is True
        print(">>> SUCCESS: VIP status verified as True.")

        # Reset VIP to False for clean test state
        await secret_cards_service.set_user_vip_status(
            db, test_telegram_id, is_vip=False, admin_name="test_runner", reason="Unit test VIP cleanup"
        )
        check_vip_revoked = await secret_cards_service.get_user_vip_status(db, test_telegram_id)
        assert check_vip_revoked["is_vip"] is False
        print(">>> SUCCESS: VIP status revocation verified as False.")

    print("\n" + "=" * 60)
    print("ALL TESTS PASSED SUCCESSFULLY! 100% VERIFIED.")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(run_tests())
