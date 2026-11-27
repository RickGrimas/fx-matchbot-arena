import asyncio
import sys
import os

# Set root directory to backend
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__))))

from app.db.session import AsyncSessionLocal, init_db
from app.models.spin_reward import SpinRewardSecret, SpinRewardDecoy
from app.models.prize_catalog import PrizeCatalogItem
from app.models.user import User
from app.services.spin_service import (
    seed_spin_system,
    rotate_wheel_from_catalog,
    NORMAL_SLOTS,
    HIGH_SLOTS
)
from sqlalchemy import select

async def run_final_e2e_test():
    print("==================================================")
    print("STARTING E2E 2-TIER LUCKY SPIN VERIFICATION")
    print("==================================================")

    await init_db()

    async with AsyncSessionLocal() as db:
        # Step 1: Ensure system is seeded properly
        print("[STEP 1] Seeding spin system & catalog...")
        await seed_spin_system(db)

        # Step 2: Verify Prize Catalog contents
        print("[STEP 2] Verifying Prize Catalog...")
        cat_items = (await db.execute(select(PrizeCatalogItem))).scalars().all()
        normal_cat = [c for c in cat_items if c.tier == 'normal']
        high_cat = [c for c in cat_items if c.tier == 'high']
        print(f"  -> Total Catalog Items: {len(cat_items)}")
        print(f"  -> Normal Tier Items: {len(normal_cat)}")
        print(f"  -> High Tier Items: {len(high_cat)}")

        assert len(cat_items) >= 15, "Catalog must have at least 15 items"
        assert len(normal_cat) >= 10, "Catalog must have at least 10 normal items"
        assert len(high_cat) >= 5, "Catalog must have at least 5 high items"

        shield_items = [c for c in cat_items if 'qalqon' in c.title.lower() or 'shield' in c.title.lower()]
        print(f"  -> Shield items found in catalog: {len(shield_items)}")
        assert len(shield_items) == 0, "Rating Shield should not exist in catalog"

        coin_300 = [c for c in cat_items if '300' in c.title and c.reward_type == 'coins']
        print(f"  -> 300 FXC replacement found: {len(coin_300)} item(s)")
        assert len(coin_300) > 0, "+300 FX Tangasi replacement must exist in catalog"

        # Step 3: Test Wheel Rotation with 2-Tier Isolation
        print("[STEP 3] Executing Wheel Rotation (10 Normal + 5 High)...")
        success = await rotate_wheel_from_catalog(db)
        assert success, "Wheel rotation failed"

        # Step 4: Verify Live Sectors
        print("[STEP 4] Verifying 15 Wheel Sectors...")
        secret_sectors = (await db.execute(
            select(SpinRewardSecret).order_by(SpinRewardSecret.slot_index)
        )).scalars().all()
        decoy_sectors = (await db.execute(
            select(SpinRewardDecoy).order_by(SpinRewardDecoy.slot_index)
        )).scalars().all()

        assert len(secret_sectors) == 15, f"Expected 15 secret sectors, got {len(secret_sectors)}"
        assert len(decoy_sectors) == 15, f"Expected 15 decoy sectors, got {len(decoy_sectors)}"

        print("  Checking High Slots (3, 6, 9, 12, 15):")
        for s in secret_sectors:
            if s.slot_index in HIGH_SLOTS:
                assert s.tier == 'high', f"Slot {s.slot_index} must be 'high', got {s.tier}"
                print(f"    Slot #{s.slot_index}: [HIGH] {s.title} ({s.reward_type}: {s.amount}) | weight={s.probability_weight}")

        print("  Checking Normal Slots (1, 2, 4, 5, 7, 8, 10, 11, 13, 14):")
        for s in secret_sectors:
            if s.slot_index in NORMAL_SLOTS:
                assert s.tier == 'normal', f"Slot {s.slot_index} must be 'normal', got {s.tier}"
                print(f"    Slot #{s.slot_index}: [NORMAL] {s.title} ({s.reward_type}: {s.amount}) | weight={s.probability_weight}")

        # Step 5: Verify Decoy Sectors Match Slots
        for d in decoy_sectors:
            if d.slot_index in HIGH_SLOTS:
                assert d.tier == 'high', f"Decoy slot {d.slot_index} must be high"
            else:
                assert d.tier == 'normal', f"Decoy slot {d.slot_index} must be normal"

        print("==================================================")
        print("ALL E2E VERIFICATIONS PASSED SUCCESSFULLY! (100%)")
        print("==================================================")

if __name__ == "__main__":
    asyncio.run(run_final_e2e_test())
