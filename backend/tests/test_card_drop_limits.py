import asyncio
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.db.session import _active_sessionmaker
from app.services.secret_cards_service import secret_cards_service
from app.api.v1.endpoints.cards import pick_mystery_card, CardPickRequest


async def run_tests():
    print("=" * 60)
    print("Testing Multi-Tier Card Drop Limits & Quota Engine...")
    print("=" * 60)

    async with _active_sessionmaker() as db:
        # 1. Test fetching limits
        limits_cfg = await secret_cards_service.get_card_drop_limits_config(db)
        print(">>> Fetched default limits config:", list(limits_cfg["rarity_limits"].keys()))
        assert "gold" in limits_cfg["rarity_limits"]
        assert "mythic" in limits_cfg["rarity_limits"]
        assert "epic" in limits_cfg["rarity_limits"]
        assert "card_limits" in limits_cfg

        # 2. Test live counters
        counters = await secret_cards_service.get_or_reset_drop_counters(db)
        print(f">>> Active Counters Period: day={counters['day_key']}, week={counters['week_key']}, month={counters['month_key']}")
        assert "gold" in counters["rarity_counts"]

        # 3. Test eligibility logic
        test_limits = {
            "rarity_limits": {
                "gold": {"daily": 1, "weekly": 4, "monthly": 15, "enabled": True},
                "mythic": {"daily": 0, "weekly": 25, "monthly": 80, "enabled": True},  # Blocked!
            },
            "card_limits": {
                "20": {"daily": 1, "weekly": 3, "monthly": 10, "enabled": True}
            }
        }
        test_counters = {
            "rarity_counts": {
                "gold": {"daily": 1, "weekly": 1, "monthly": 1},  # Reached daily limit!
                "mythic": {"daily": 0, "weekly": 0, "monthly": 0},
            },
            "card_counts": {
                "20": {"daily": 1, "weekly": 1, "monthly": 1}
            }
        }

        # Gold should be blocked because daily limit is 1 and current daily is 1
        is_ok, reason = secret_cards_service.check_card_eligibility(20, "gold", test_limits, test_counters)
        print(">>> Gold Card Eligibility (should be False):", is_ok, "| Reason:", reason)
        assert is_ok is False

        # Mythic should be blocked because daily limit is 0
        is_ok, reason = secret_cards_service.check_card_eligibility(17, "mythic", test_limits, test_counters)
        print(">>> Mythic Card Eligibility (should be False):", is_ok, "| Reason:", reason)
        assert is_ok is False

        # Standard card should be OK
        is_ok, reason = secret_cards_service.check_card_eligibility(1, "standard", test_limits, test_counters)
        print(">>> Standard Card Eligibility (should be True):", is_ok)
        assert is_ok is True

        # 4. Test telemetry
        telemetry = await secret_cards_service.get_card_limits_telemetry(db)
        print(">>> Telemetry badges keys:", list(telemetry["summary_badges"].keys()))
        assert "gold" in telemetry["summary_badges"]
        assert "card_20" in telemetry["summary_badges"]
        print(">>> Time until midnight in Tashkent:", telemetry["time_until_midnight"])

        # 5. Test pick_mystery_card execution
        from app.models.user import User
        test_tg = 9988776655
        mock_user = User(id=999, telegram_id=test_tg, username="test_player", role="player", coins=5000)
        req = CardPickRequest(slot_index=5)
        pick_res = await pick_mystery_card(payload=req, telegram_id=test_tg, current_user=mock_user, db=db, _rate_limit=True)
        print(f">>> Pick Result: success={pick_res.success}, picked_card={pick_res.picked_card.get('name')}, rarity={pick_res.picked_card.get('rarity')}")
        assert pick_res.success is True
        assert len(pick_res.all_slots) == 25
        assert pick_res.slot_index == 5
        assert pick_res.all_slots[5]["id"] == pick_res.picked_card["id"]

    print("=" * 60)
    print("ALL MULTI-TIER DROP LIMIT TESTS PASSED SUCCESSFULLY!")
    print("=" * 60)


if __name__ == "__main__":
    asyncio.run(run_tests())
