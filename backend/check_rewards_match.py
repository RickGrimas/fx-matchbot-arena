import asyncio
import os
import sys

# Ensure backend path is in sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.db.session import AsyncSessionLocal, init_db
from app.models.spin_reward import SpinRewardSecret, SpinRewardDecoy
from sqlalchemy import select

async def main():
    await init_db()
    async with AsyncSessionLocal() as db:
        res_sec = await db.execute(select(SpinRewardSecret).order_by(SpinRewardSecret.slot_index))
        secrets = res_sec.scalars().all()
        res_dec = await db.execute(select(SpinRewardDecoy).order_by(SpinRewardDecoy.slot_index))
        decoys = res_dec.scalars().all()
        
        print(f"Total Secrets in DB: {len(secrets)}")
        print(f"Total Decoys in DB: {len(decoys)}")
        
        all_matched = True
        for s in secrets:
            d = next((x for x in decoys if x.slot_index == s.slot_index), None)
            d_title = d.title if d else "MISSING"
            d_amt = d.amount if d else 0
            d_type = d.reward_type if d else ""
            match = (s.title == d_title and s.amount == d_amt and s.reward_type == d_type)
            if not match:
                all_matched = False
            print(f"Slot {s.slot_index:2d}: Secret='{s.title}' ({s.amount} {s.reward_type}, w={s.probability_weight}, cap={s.daily_max_drop}) | Decoy='{d_title}' ({d_amt} {d_type}) | Match={match}")
            
        print("\nAll 15 slots match between Secret and Decoy:", all_matched)

if __name__ == "__main__":
    asyncio.run(main())
