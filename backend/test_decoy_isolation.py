import asyncio
import os
import sys

# Ensure backend path is in sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.db.session import AsyncSessionLocal, init_db
from app.models.spin_reward import SpinRewardSecret, SpinRewardDecoy
from app.api.v1.endpoints.spin_game import play_spin
from sqlalchemy import select

async def run_decoy_isolation_test():
    print("=" * 65)
    print("VERIFICATION: DECOY VS TRUE RNG ISOLATION TEST")
    print("=" * 65)
    
    await init_db()
    
    async with AsyncSessionLocal() as db:
        # Step 1: Set Secret Matrix Slot 1 (60 UC) to weight = 0.0 (BLOCKED)
        sec_stmt = select(SpinRewardSecret).where(SpinRewardSecret.slot_index == 1)
        sec_res = await db.execute(sec_stmt)
        sec_slot1 = sec_res.scalar_one()
        sec_slot1.probability_weight = 0.0
        sec_slot1.is_active = True
        
        # Step 2: Set Decoy (Super Admin) Slot 1 (60 UC) fake_percentage to 80.0% (HUGE DECOY)
        dec_stmt = select(SpinRewardDecoy).where(SpinRewardDecoy.slot_index == 1)
        dec_res = await db.execute(dec_stmt)
        dec_slot1 = dec_res.scalar_one()
        dec_slot1.fake_percentage = 80.0
        
        # Ensure Slot 13 (+0.1 Ball) has positive weight for drops
        sec_stmt13 = select(SpinRewardSecret).where(SpinRewardSecret.slot_index == 13)
        sec_res13 = await db.execute(sec_stmt13)
        sec_slot13 = sec_res13.scalar_one()
        sec_slot13.probability_weight = 15.0
        sec_slot13.daily_max_drop = 0
        
        await db.commit()
        
        print(f"Decoy (Super Admin) Slot 1 fake_percentage = {dec_slot1.fake_percentage}% (Shows 80% to players/sub-admins)")
        print(f"Secret Room Slot 1 probability_weight = {sec_slot1.probability_weight} (Set to 0.0 by Master Admin)")
        
        # Step 3: Simulate 500 spins through authoritative play_spin API
        TOTAL_SPINS = 500
        print(f"\nSimulating {TOTAL_SPINS} spins via server True RNG...")
        
        slot1_drops = 0
        for _ in range(TOTAL_SPINS):
            res = await play_spin(telegram_id=123456789, db=db)
            if res["slot_index"] == 1:
                slot1_drops += 1
                
        print(f"Result: Slot 1 (60 UC) dropped: {slot1_drops} out of {TOTAL_SPINS} spins!")
        
        assert slot1_drops == 0, f"FAILURE: Slot 1 dropped {slot1_drops} times despite 0.0 Secret Weight!"
        print("\n[VERIFIED SUCCESS]: Super Admin Decoy fake_percentage (80%) DID NOT leak into real drops.")
        print("Real drops are 100% governed by Secret Stealth Matrix (0 drops occurred)!")
        
        # Reset Slot 1 Decoy back to normal
        dec_slot1.fake_percentage = 1.5
        sec_slot1.probability_weight = 1.5
        await db.commit()
        print("Restored Slot 1 Decoy fake_percentage to 1.5%.")

if __name__ == "__main__":
    asyncio.run(run_decoy_isolation_test())
