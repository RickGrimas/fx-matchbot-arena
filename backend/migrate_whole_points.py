import asyncio
import sys
import os

# Set root directory to backend
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__))))

from app.db.session import AsyncSessionLocal, init_db
from app.models.spin_reward import SpinRewardSecret, SpinRewardDecoy
from app.models.prize_catalog import PrizeCatalogItem
from app.services.spin_service import (
    seed_spin_system,
    rotate_wheel_from_catalog,
    NORMAL_SLOTS,
    HIGH_SLOTS
)
from sqlalchemy import select

async def main():
    print("==================================================")
    print("MIGRATING WHEEL POINTS TO CLEAN WHOLE NUMBERS")
    print("==================================================")

    await init_db()

    async with AsyncSessionLocal() as db:
        # 1. Run seed_spin_system
        print("[1] Executing seed_spin_system...")
        seed_res = await seed_spin_system(db)
        print(f"  Result: {seed_res}")

        # 2. Inspect and fix any remaining fractional points in catalog
        print("[2] Checking prize_catalog for fractional points...")
        cat_items = (await db.execute(select(PrizeCatalogItem))).scalars().all()
        fixed_cat = 0
        for item in cat_items:
            if item.reward_type == 'ball':
                orig_title = item.title
                orig_amount = item.amount
                if '0.1' in item.title or item.amount <= 0.15:
                    item.title = '+1 Reyting Ball'
                    item.amount = 1.0
                    item.default_weight = 14.0
                elif '0.2' in item.title or item.amount <= 0.3:
                    item.title = '+2 Reyting Ball'
                    item.amount = 2.0
                    item.default_weight = 9.0
                elif '0.5' in item.title or (item.amount > 0.3 and item.amount < 1.0):
                    item.title = '+3 Reyting Ball'
                    item.amount = 3.0
                    item.default_weight = 6.0
                elif '1.0' in item.title and item.amount == 1.0:
                    item.title = '+3 Reyting Ball'
                    item.amount = 3.0
                    item.default_weight = 6.0
                else:
                    item.amount = float(int(item.amount)) if item.amount >= 1.0 else 1.0

                if item.title != orig_title or item.amount != orig_amount:
                    fixed_cat += 1
                    print(f"  Fixed catalog #{item.id}: '{orig_title}' ({orig_amount}) -> '{item.title}' ({item.amount})")

        # 3. Ensure +5 G'alaba Balli exists in catalog
        has_5_ball = any(item.reward_type == 'ball' and item.amount >= 5.0 for item in cat_items)
        if not has_5_ball:
            print("  Adding '+5 G'alaba Balli' to catalog...")
            ball_5_item = PrizeCatalogItem(
                title="+5 G'alaba Balli",
                reward_type="ball",
                amount=5.0,
                tier="normal",
                default_weight=4.0,
                daily_max_drop=0,
                icon_name="grade",
                color_hex="#fbbf24",
                is_active=True
            )
            db.add(ball_5_item)

        await db.commit()

        # 4. Rotate wheel to refresh all 15 sectors
        print("[3] Rotating wheel with clean whole numbers...")
        await rotate_wheel_from_catalog(db)

        # 5. Verify all active sectors
        print("[4] Verifying 15 Active Sectors...")
        secret_sectors = (await db.execute(
            select(SpinRewardSecret).order_by(SpinRewardSecret.slot_index)
        )).scalars().all()

        decoy_sectors = (await db.execute(
            select(SpinRewardDecoy).order_by(SpinRewardDecoy.slot_index)
        )).scalars().all()

        fractional_count = 0
        for s in secret_sectors:
            if s.reward_type == 'ball':
                is_whole = (s.amount == int(s.amount))
                print(f"  Slot #{s.slot_index}: '{s.title}' | amount={s.amount} | whole={is_whole}")
                if not is_whole or s.amount < 1.0:
                    fractional_count += 1

        assert fractional_count == 0, f"Found {fractional_count} fractional ball rewards!"

        print("==================================================")
        print("ALL BALL REWARDS ARE NOW CLEAN WHOLE INTEGERS! (100% SUCCESS)")
        print("==================================================")

if __name__ == '__main__':
    asyncio.run(main())
