import asyncio
import os
import sys

# Ensure backend path is in sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.db.session import AsyncSessionLocal, init_db
from app.models.spin_reward import SpinRewardSecret, SpinRewardDecoy
from app.api.v1.endpoints.spin_game import play_spin
from sqlalchemy import select

async def run_stress_test():
    print("=" * 60)
    print("FX TDM TRUE RNG & ZERO-PROBABILITY STRESS TEST")
    print("=" * 60)
    
    await init_db()
    
    async with AsyncSessionLocal() as db:
        # 1. Fetch current Secret rewards
        stmt = select(SpinRewardSecret).order_by(SpinRewardSecret.slot_index.asc())
        res = await db.execute(stmt)
        rewards = res.scalars().all()
        
        print(f"Loaded {len(rewards)} secret rewards from database.")
        
        # Test Case 1: Set Slot 1 (60 UC) and Slot 15 (Airdrop/Glacier) to weight = 0.0
        # Slot 2, 3, 5, 9, 13 to positive weights
        for r in rewards:
            if r.slot_index in [1, 15]:
                r.probability_weight = 0.0
                r.daily_max_drop = 0
            elif r.slot_index == 2:
                r.probability_weight = 5.0
            elif r.slot_index == 6:
                r.probability_weight = 10.0
            elif r.slot_index == 13:
                r.probability_weight = 15.0
            else:
                r.probability_weight = 2.0
            r.current_day_drops = 0
            r.is_active = True
            
        await db.commit()
        print("Configured weights: Slot 1 (60 UC) = 0.0, Slot 15 (Glacier/Airdrop) = 0.0.")
        
        # Simulate 2,000 spins
        TOTAL_SPINS = 2000
        print(f"Executing {TOTAL_SPINS} authoritative RNG spins...")
        
        drop_counts = {r.slot_index: 0 for r in rewards}
        
        for i in range(TOTAL_SPINS):
            res = await play_spin(telegram_id=123456789, db=db)
            slot = res["slot_index"]
            drop_counts[slot] += 1
            
        print("\nDrop Results across 2,000 spins:")
        print("-" * 50)
        for slot_idx in sorted(drop_counts.keys()):
            cnt = drop_counts[slot_idx]
            pct = (cnt / TOTAL_SPINS) * 100
            name = next(r.title for r in rewards if r.slot_index == slot_idx)
            is_zero = (slot_idx in [1, 15])
            status_str = "BLOCKED (0%)" if is_zero else "ACTIVE"
            print(f"Slot {slot_idx:2d} [{status_str:12s}]: {name:30s} -> {cnt:4d} drops ({pct:5.2f}%)")
            
        # Assertions
        assert drop_counts[1] == 0, f"SECURITY FAILURE: Slot 1 dropped {drop_counts[1]} times despite weight 0.0!"
        assert drop_counts[15] == 0, f"SECURITY FAILURE: Slot 15 dropped {drop_counts[15]} times despite weight 0.0!"
        print("\n[PASSED] Test 1: Zero-weight items dropped EXACTLY 0 times out of 2,000 spins (100% guarantee)!")
        
        # Test Case 2: Daily cap exhaustion with 0-weight items present
        # Set Slot 2 daily_max_drop = 5, all others = 0.0 except Slot 13 (consolation)
        for r in rewards:
            if r.slot_index == 2:
                r.probability_weight = 10.0
                r.daily_max_drop = 5
            elif r.slot_index == 13:
                r.probability_weight = 10.0
                r.daily_max_drop = 0
            else:
                r.probability_weight = 0.0
                r.daily_max_drop = 0
            r.current_day_drops = 0
        await db.commit()
        
        print("\nExecuting Test 2: Daily cap exhaustion on Slot 2 (cap=5)...")
        cap_drops = {r.slot_index: 0 for r in rewards}
        for _ in range(50):
            res = await play_spin(telegram_id=123456789, db=db)
            cap_drops[res["slot_index"]] += 1
            
        print(f"Slot 2 dropped: {cap_drops[2]} (max cap is 5)")
        print(f"Slot 13 (consolation) dropped: {cap_drops[13]}")
        print(f"Zero-weight slots dropped: {sum(cap_drops[s] for s in cap_drops if s not in [2, 13])}")
        
        assert cap_drops[2] == 5, f"Slot 2 should drop exactly 5 times, got {cap_drops[2]}"
        assert sum(cap_drops[s] for s in cap_drops if s not in [2, 13]) == 0, "Zero weight slots leaked during fallback!"
        print("[PASSED] Test 2: Fallback logic never leaks zero-weight rewards!")

        # Reset back to realistic default probabilities
        defaults = {
            1: 1.5, 2: 4.5, 3: 5.0, 4: 1.0, 5: 7.0,
            6: 9.0, 7: 4.0, 8: 8.0, 9: 15.0, 10: 6.0,
            11: 4.0, 12: 10.0, 13: 17.0, 14: 7.0, 15: 1.0
        }
        for r in rewards:
            r.probability_weight = defaults.get(r.slot_index, 5.0)
            r.current_day_drops = 0
        await db.commit()
        print("\nDatabase reset to standard balanced probabilities.")

if __name__ == "__main__":
    asyncio.run(run_stress_test())
