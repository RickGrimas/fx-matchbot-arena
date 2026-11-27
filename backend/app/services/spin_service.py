import re
import logging
import random
from datetime import datetime, timezone, timedelta
from typing import List, Dict, Any, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.prize_catalog import PrizeCatalogItem
from app.models.spin_reward import SpinRewardDecoy, SpinRewardSecret

logger = logging.getLogger("fxtdm.spin_service")

# 2:1 Interleaved 15-Sector Wheel Layout (10 Normal + 5 High)
# Every 3rd sector is a High Tier sector (Slot 3, 6, 9, 12, 15)
NORMAL_SLOTS = [1, 2, 4, 5, 7, 8, 10, 11, 13, 14]  # 10 sectors
HIGH_SLOTS = [3, 6, 9, 12, 15]                      # 5 sectors

# Official 15 PUBG Rewards for initial seeding (10 Normal + 5 High, 100% V2 Eco-System)
INITIAL_PUBG_REWARDS = [
    # Slot 1: Normal (+100 FX Tangasi)
    {
        "slot_index": 1,
        "title": "+100 FX Tangasi",
        "short_name": "+100 FXC",
        "reward_type": "coins",
        "amount": 100.0,
        "tier": "normal",
        "icon_name": "toll",
        "color_hex": "#00f0ff",
        "fake_percentage": 6.0,
        "probability_weight": 6.0,
        "daily_max_drop": -1,
    },
    # Slot 2: Normal (1x Karta Ochish Imkoni)
    {
        "slot_index": 2,
        "title": "1x Karta Ochish Imkoni",
        "short_name": "1x Karta",
        "reward_type": "card_pick",
        "amount": 1.0,
        "tier": "normal",
        "icon_name": "style",
        "color_hex": "#c084fc",
        "fake_percentage": 9.0,
        "probability_weight": 9.0,
        "daily_max_drop": -1,
    },
    # Slot 3: HIGH #1 (60 UC)
    {
        "slot_index": 3,
        "title": "60 UC Vauchyer",
        "short_name": "60 UC",
        "reward_type": "uc",
        "amount": 60.0,
        "tier": "high",
        "icon_name": "monetization_on",
        "color_hex": "#ffd700",
        "fake_percentage": 1.5,
        "probability_weight": 1.5,
        "daily_max_drop": 5,
    },
    # Slot 4: Normal (+300 FX Tangasi)
    {
        "slot_index": 4,
        "title": "+300 FX Tangasi",
        "short_name": "+300 FXC",
        "reward_type": "coins",
        "amount": 300.0,
        "tier": "normal",
        "icon_name": "toll",
        "color_hex": "#00f0ff",
        "fake_percentage": 8.0,
        "probability_weight": 8.0,
        "daily_max_drop": -1,
    },
    # Slot 5: Normal (To'liq Quvvat Booster)
    {
        "slot_index": 5,
        "title": "To'liq Quvvat Booster",
        "short_name": "To'liq Quvvat",
        "reward_type": "energy_refill",
        "amount": 1.0,
        "tier": "normal",
        "icon_name": "bolt",
        "color_hex": "#22c55e",
        "fake_percentage": 7.0,
        "probability_weight": 7.0,
        "daily_max_drop": 30,
    },
    # Slot 6: HIGH #2 (30 UC)
    {
        "slot_index": 6,
        "title": "30 UC Vauchyer",
        "short_name": "30 UC",
        "reward_type": "uc",
        "amount": 30.0,
        "tier": "high",
        "icon_name": "monetization_on",
        "color_hex": "#f59e0b",
        "fake_percentage": 4.0,
        "probability_weight": 4.0,
        "daily_max_drop": 10,
    },
    # Slot 7: Normal (+250 FX Tangasi)
    {
        "slot_index": 7,
        "title": "+250 FX Tangasi",
        "short_name": "+250 FXC",
        "reward_type": "coins",
        "amount": 250.0,
        "tier": "normal",
        "icon_name": "toll",
        "color_hex": "#00f0ff",
        "fake_percentage": 8.0,
        "probability_weight": 8.0,
        "daily_max_drop": -1,
    },
    # Slot 8: Normal (Classic Crate Kupon)
    {
        "slot_index": 8,
        "title": "Classic Crate Kupon",
        "short_name": "Kupon",
        "reward_type": "ticket",
        "amount": 1.0,
        "tier": "normal",
        "icon_name": "inventory_2",
        "color_hex": "#fb923c",
        "fake_percentage": 6.0,
        "probability_weight": 6.0,
        "daily_max_drop": 20,
    },
    # Slot 9: HIGH #3 (Secret Airdrop)
    {
        "slot_index": 9,
        "title": "Secret Airdrop Sandig'i",
        "short_name": "Airdrop",
        "reward_type": "item",
        "amount": 1.0,
        "tier": "high",
        "icon_name": "package_2",
        "color_hex": "#ff0055",
        "fake_percentage": 1.0,
        "probability_weight": 1.0,
        "daily_max_drop": 2,
    },
    # Slot 10: Normal (+50 FX Tangasi)
    {
        "slot_index": 10,
        "title": "+50 FX Tangasi",
        "short_name": "+50 FXC",
        "reward_type": "coins",
        "amount": 50.0,
        "tier": "normal",
        "icon_name": "toll",
        "color_hex": "#94a3b8",
        "fake_percentage": 14.0,
        "probability_weight": 14.0,
        "daily_max_drop": -1,
    },
    # Slot 11: Normal (+500 FX Tangasi)
    {
        "slot_index": 11,
        "title": "+500 FX Tangasi",
        "short_name": "+500 FXC",
        "reward_type": "coins",
        "amount": 500.0,
        "tier": "normal",
        "icon_name": "toll",
        "color_hex": "#00f0ff",
        "fake_percentage": 7.0,
        "probability_weight": 7.0,
        "daily_max_drop": -1,
    },
    # Slot 12: HIGH #4 (2x Karta Ochish Imkoni)
    {
        "slot_index": 12,
        "title": "2x Karta Ochish Imkoni",
        "short_name": "2x Karta",
        "reward_type": "card_pick",
        "amount": 2.0,
        "tier": "high",
        "icon_name": "style",
        "color_hex": "#ff0055",
        "fake_percentage": 1.0,
        "probability_weight": 1.0,
        "daily_max_drop": 5,
    },
    # Slot 13: Normal (+1 Qo'shimcha Urinish)
    {
        "slot_index": 13,
        "title": "+1 Qo'shimcha Urinish",
        "short_name": "+1 Omad",
        "reward_type": "spin",
        "amount": 1.0,
        "tier": "normal",
        "icon_name": "replay",
        "color_hex": "#34d399",
        "fake_percentage": 10.0,
        "probability_weight": 10.0,
        "daily_max_drop": -1,
    },
    # Slot 14: Normal (+750 FX Tangasi)
    {
        "slot_index": 14,
        "title": "+750 FX Tangasi",
        "short_name": "+750 FXC",
        "reward_type": "coins",
        "amount": 750.0,
        "tier": "normal",
        "icon_name": "toll",
        "color_hex": "#fbbf24",
        "fake_percentage": 4.0,
        "probability_weight": 4.0,
        "daily_max_drop": -1,
    },
    # Slot 15: HIGH #5 (Premium Crate Kupon)
    {
        "slot_index": 15,
        "title": "Premium Crate Kupon",
        "short_name": "Prem Kupon",
        "reward_type": "ticket",
        "amount": 1.0,
        "tier": "high",
        "icon_name": "redeem",
        "color_hex": "#d946ef",
        "fake_percentage": 4.0,
        "probability_weight": 4.0,
        "daily_max_drop": 15,
    },
]


def get_tashkent_now() -> datetime:
    """Returns current datetime in Tashkent timezone (UTC+5)."""
    return datetime.now(timezone(timedelta(hours=5)))


def get_time_until_tashkent_midnight() -> Dict[str, Any]:
    """Calculates time until the next 00:00:00 midnight in Tashkent (UTC+5)."""
    now = get_tashkent_now()
    # Next midnight in Tashkent
    next_midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    diff = next_midnight - now
    total_seconds = int(diff.total_seconds())
    hours = total_seconds // 3600
    minutes = (total_seconds % 3600) // 60
    seconds = total_seconds % 60
    formatted = f"{hours:02d}:{minutes:02d}:{seconds:02d}"
    human_str = f"{hours} soat {minutes} daqiqa"
    return {
        "total_seconds": total_seconds,
        "hours": hours,
        "minutes": minutes,
        "seconds": seconds,
        "formatted": formatted,
        "human_str": human_str,
        "next_midnight_iso": next_midnight.isoformat(),
        "current_tashkent_time": now.strftime("%Y-%m-%d %H:%M:%S")
    }


async def seed_spin_system(db: AsyncSession) -> Dict[str, Any]:
    """
    Ensures that:
    1. prize_catalog has initial rewards (10 normal + 5 high). Replaces Reyting Qalqoni.
    2. spin_rewards_decoy has all 15 sectors with correct tier metadata.
    3. spin_rewards_secret has all 15 sectors with strict tier probability weights.
    Completely idempotent.
    """
    seeded_catalog = 0
    seeded_decoy = 0
    seeded_secret = 0

    # 1. Check Prize Catalog
    cat_stmt = select(PrizeCatalogItem)
    cat_res = await db.execute(cat_stmt)
    existing_catalog = cat_res.scalars().all()

    if not existing_catalog:
        logger.info("Prize catalog is empty. Auto-seeding 15 default PUBG rewards (10 normal + 5 high)...")
        for r in INITIAL_PUBG_REWARDS:
            item = PrizeCatalogItem(
                title=r["title"],
                reward_type=r["reward_type"],
                amount=r["amount"],
                tier=r["tier"],
                default_weight=r["probability_weight"],
                daily_max_drop=r.get("daily_max_drop", -1),
                icon_name=r["icon_name"],
                color_hex=r["color_hex"],
                is_active=True
            )
            db.add(item)
            seeded_catalog += 1
        await db.flush()
    else:
        # Check, clean up and synchronize existing catalog items with strict tiering
        for item in existing_catalog:
            if item.reward_type == "shield" or "qalqon" in item.title.lower():
                logger.info(f"Replacing obsolete Rating Shield (ID #{item.id}) with +300 FX Tangasi...")
                item.title = "+300 FX Tangasi"
                item.reward_type = "coins"
                item.amount = 300.0
                item.tier = "normal"
                item.default_weight = 8.0
                item.daily_max_drop = -1
                item.icon_name = "toll"
                item.color_hex = "#00f0ff"
            elif item.reward_type == "ball":
                logger.info(f"Replacing obsolete Rating Ball (ID #{item.id}) with V2 reward...")
                if "1" in item.title or item.amount <= 1.0:
                    item.title = "+50 FX Tangasi"
                    item.reward_type = "coins"
                    item.amount = 50.0
                    item.icon_name = "toll"
                    item.color_hex = "#94a3b8"
                    item.default_weight = 14.0
                elif "2" in item.title:
                    item.title = "1x Karta Ochish Imkoni"
                    item.reward_type = "card_pick"
                    item.amount = 1.0
                    item.icon_name = "style"
                    item.color_hex = "#c084fc"
                    item.default_weight = 9.0
                elif "3" in item.title:
                    item.title = "+100 FX Tangasi"
                    item.reward_type = "coins"
                    item.amount = 100.0
                    item.icon_name = "toll"
                    item.color_hex = "#00f0ff"
                    item.default_weight = 6.0
                else:
                    item.title = "+750 FX Tangasi"
                    item.reward_type = "coins"
                    item.amount = 750.0
                    item.icon_name = "toll"
                    item.color_hex = "#fbbf24"
                    item.default_weight = 4.0
                item.tier = "normal"
                item.daily_max_drop = -1
            elif item.reward_type == "vip":
                logger.info(f"Replacing obsolete VIP Ticket (ID #{item.id}) with +250 FX Tangasi...")
                item.title = "+250 FX Tangasi"
                item.reward_type = "coins"
                item.amount = 250.0
                item.tier = "normal"
                item.icon_name = "toll"
                item.color_hex = "#00f0ff"
                item.default_weight = 8.0
                item.daily_max_drop = -1
            elif item.reward_type == "booster":
                if item.amount >= 3.0:
                    logger.info(f"Replacing obsolete X3 Booster (ID #{item.id}) with 2x Karta Ochish...")
                    item.title = "2x Karta Ochish Imkoni"
                    item.reward_type = "card_pick"
                    item.amount = 2.0
                    item.tier = "high"
                    item.icon_name = "style"
                    item.color_hex = "#ff0055"
                    item.default_weight = 1.0
                    item.daily_max_drop = 5
                else:
                    logger.info(f"Replacing obsolete X2 Booster (ID #{item.id}) with To'liq Quvvat Booster...")
                    item.title = "To'liq Quvvat Booster"
                    item.reward_type = "energy_refill"
                    item.amount = 1.0
                    item.tier = "normal"
                    item.icon_name = "bolt"
                    item.color_hex = "#22c55e"
                    item.default_weight = 7.0
                    item.daily_max_drop = 30
            else:
                # Classify High vs Normal tier strictly based on reward value
                is_high_item = (
                    item.reward_type in ["uc", "item"]
                    or "uc" in item.title.lower()
                    or "airdrop" in item.title.lower()
                    or (item.reward_type == "card_pick" and item.amount >= 2.0)
                    or "premium" in item.title.lower()
                )
                if is_high_item:
                    item.tier = "high"
                    if item.default_weight is None:
                        item.default_weight = 1.5
                    if item.daily_max_drop is None:
                        item.daily_max_drop = 5
                else:
                    item.tier = "normal"
                    if item.default_weight is None:
                        item.default_weight = 8.0
                    if item.daily_max_drop is None:
                        item.daily_max_drop = -1
        await db.flush()

        # Guarantee at least 10 normal catalog items exist for 10 normal wheel slots
        normal_count = sum(1 for item in existing_catalog if item.tier == "normal")
        if normal_count < len(NORMAL_SLOTS):
            for r in INITIAL_PUBG_REWARDS:
                if r["tier"] == "normal":
                    exists = any(item.title.strip() == r["title"].strip() for item in existing_catalog)
                    if not exists:
                        new_item = PrizeCatalogItem(
                            title=r["title"],
                            reward_type=r["reward_type"],
                            amount=r["amount"],
                            tier="normal",
                            default_weight=r["probability_weight"],
                            daily_max_drop=r.get("daily_max_drop", -1),
                            icon_name=r["icon_name"],
                            color_hex=r["color_hex"],
                            is_active=True
                        )
                        db.add(new_item)
                        seeded_catalog += 1
            await db.flush()

    # 2. Check Decoy Sectors (1..15)
    decoy_stmt = select(SpinRewardDecoy).order_by(SpinRewardDecoy.slot_index.asc())
    decoy_res = await db.execute(decoy_stmt)
    existing_decoy = {d.slot_index: d for d in decoy_res.scalars().all()}

    for r in INITIAL_PUBG_REWARDS:
        slot = r["slot_index"]
        if slot not in existing_decoy:
            decoy_item = SpinRewardDecoy(
                slot_index=slot,
                title=r["title"],
                reward_type=r["reward_type"],
                amount=r["amount"],
                tier=r["tier"],
                fake_percentage=r["fake_percentage"],
                icon_name=r["icon_name"],
                color_hex=r["color_hex"]
            )
            db.add(decoy_item)
            seeded_decoy += 1
        else:
            # Synchronize existing decoy slot with the authoritative V2 INITIAL_PUBG_REWARDS
            dec = existing_decoy[slot]
            if dec.reward_type in ["ball", "shield", "vip"] or (slot in [5, 12] and dec.reward_type == "booster"):
                dec.title = r["title"]
                dec.reward_type = r["reward_type"]
                dec.amount = r["amount"]
                dec.tier = r["tier"]
                dec.fake_percentage = r["fake_percentage"]
                dec.icon_name = r["icon_name"]
                dec.color_hex = r["color_hex"]
            else:
                dec.tier = "high" if slot in HIGH_SLOTS else "normal"

    # 3. Check Secret Sectors (1..15)
    secret_stmt = select(SpinRewardSecret).order_by(SpinRewardSecret.slot_index.asc())
    secret_res = await db.execute(secret_stmt)
    existing_secret = {s.slot_index: s for s in secret_res.scalars().all()}

    now_utc = datetime.utcnow()
    for r in INITIAL_PUBG_REWARDS:
        slot = r["slot_index"]
        if slot not in existing_secret:
            secret_item = SpinRewardSecret(
                slot_index=slot,
                title=r["title"],
                reward_type=r["reward_type"],
                amount=r["amount"],
                tier=r["tier"],
                probability_weight=r["probability_weight"],
                daily_max_drop=r.get("daily_max_drop", -1),
                current_day_drops=0,
                last_drop_reset_at=now_utc,
                is_active=True,
                icon_name=r["icon_name"],
                color_hex=r["color_hex"]
            )
            db.add(secret_item)
            seeded_secret += 1
        else:
            # Synchronize existing secret slot with the authoritative V2 INITIAL_PUBG_REWARDS
            sec = existing_secret[slot]
            if sec.reward_type in ["ball", "shield", "vip"] or (slot in [5, 12] and sec.reward_type == "booster"):
                sec.title = r["title"]
                sec.reward_type = r["reward_type"]
                sec.amount = r["amount"]
                sec.tier = r["tier"]
                sec.probability_weight = r["probability_weight"]
                sec.daily_max_drop = r.get("daily_max_drop", -1)
                sec.icon_name = r["icon_name"]
                sec.color_hex = r["color_hex"]
            else:
                sec.tier = "high" if slot in HIGH_SLOTS else "normal"

    await db.commit()
    logger.info(f"Spin system verification complete: catalog+{seeded_catalog}, decoy+{seeded_decoy}, secret+{seeded_secret}")
    return {
        "seeded_catalog": seeded_catalog,
        "seeded_decoy": seeded_decoy,
        "seeded_secret": seeded_secret
    }


def generate_sector_short_name(title: str, reward_type: Optional[str] = None, amount: Optional[float] = None) -> str:
    """
    Generate an ultra-compact, high-clarity tactical label for wheel sector display (<= 12 chars).
    Examples:
      +100 FX Tangasi -> +100 FXC
      60 UC Vauchyer -> 60 UC
      1x Karta Ochish Imkoni -> 1x Karta
      To'liq Quvvat Booster -> To'liq Quvvat
      Classic Crate Kupon -> Kupon
      PUBG Airdrop Sandig'i -> Airdrop
      Premium Crate Kupon -> Prem Kupon
      +1 Qo'shimcha Omad / Urinish -> +1 Omad
    """
    r_type = (reward_type or "").lower().strip()
    amt = int(amount) if amount and amount > 0 else 0
    t_lower = (title or "").lower().strip()

    if r_type in ["coins", "coin"] or "tangasi" in t_lower or "fxc" in t_lower:
        val = amt or (int(re.search(r'\d+', title).group()) if re.search(r'\d+', title) else 100)
        return f"+{val} FXC"

    if r_type == "uc" or "uc" in t_lower:
        val = amt or (int(re.search(r'\d+', title).group()) if re.search(r'\d+', title) else 30)
        return f"{val} UC"

    if r_type in ["card_pick", "pick", "card"] or "karta" in t_lower:
        val = amt or (int(re.search(r'\d+', title).group()) if re.search(r'\d+', title) else 1)
        return f"{val}x Karta"

    if r_type in ["energy_refill", "energy"] or "quvvat" in t_lower or "booster" in t_lower:
        return "To'liq Quvvat"

    if r_type in ["spin", "spins"] or "urinish" in t_lower or "omad" in t_lower:
        val = amt or (int(re.search(r'\d+', title).group()) if re.search(r'\d+', title) else 1)
        return f"+{val} Omad"

    if "airdrop" in t_lower:
        return "Airdrop"
    if "premium" in t_lower:
        return "Prem Kupon"
    if "classic" in t_lower or "kupon" in t_lower:
        return "Kupon"
    if "sandiq" in t_lower or "crate" in t_lower:
        return "Sandiq"

    # If title is short enough
    if len(title) <= 12:
        return title

    # Fallback to first two words or 12 chars
    words = title.split()
    if len(words) >= 2 and len(f"{words[0]} {words[1]}") <= 12:
        return f"{words[0]} {words[1]}"
    return title[:12].strip()


async def rotate_wheel_from_catalog(
    db: AsyncSession,
    triggered_by: str = "AUTO_00_00_SCHEDULER"
) -> Dict[str, Any]:
    """
    Populate the 15 active wheel sectors using active items from the Master Prize Catalog.
    Strictly follows 2-Tier Isolation:
    - 10 Normal Slots: [1, 2, 4, 5, 7, 8, 10, 11, 13, 14] populated ONLY from Normal catalog items.
    - 5 High Slots: [3, 6, 9, 12, 15] populated ONLY from High catalog items.
    Synchronizes Decoy and Secret representations in lockstep.
    Carries over prize template's default_weight and daily_max_drop directly to prevent RNG miscalculations!
    Resets current_day_drops to 0 for a fresh day.
    """
    # 1. Ensure slots and seeded items exist
    await seed_spin_system(db)

    # 2. Fetch active catalog prizes
    stmt = select(PrizeCatalogItem).where(PrizeCatalogItem.is_active == True)
    res = await db.execute(stmt)
    active_prizes = res.scalars().all()

    if not active_prizes:
        logger.warning("No active prizes found in catalog. Re-activating all catalog items...")
        all_stmt = select(PrizeCatalogItem)
        all_res = await db.execute(all_stmt)
        active_prizes = all_res.scalars().all()
        for p in active_prizes:
            p.is_active = True
        await db.flush()

    # Split into Normal and High pools
    normal_prizes = [p for p in active_prizes if (getattr(p, 'tier', 'normal') or 'normal') == 'normal']
    high_prizes = [p for p in active_prizes if getattr(p, 'tier', 'normal') == 'high']

    # Fallback to initial pool defaults if either pool is empty
    if not normal_prizes:
        normal_defaults = [r for r in INITIAL_PUBG_REWARDS if r["tier"] == "normal"]
        for r in normal_defaults:
            item = PrizeCatalogItem(
                title=r["title"],
                reward_type=r["reward_type"],
                amount=r["amount"],
                tier="normal",
                default_weight=r["probability_weight"],
                daily_max_drop=r.get("daily_max_drop", -1),
                icon_name=r["icon_name"],
                color_hex=r["color_hex"],
                is_active=True
            )
            db.add(item)
            normal_prizes.append(item)
        await db.flush()

    if not high_prizes:
        high_defaults = [r for r in INITIAL_PUBG_REWARDS if r["tier"] == "high"]
        for r in high_defaults:
            item = PrizeCatalogItem(
                title=r["title"],
                reward_type=r["reward_type"],
                amount=r["amount"],
                tier="high",
                default_weight=r["probability_weight"],
                daily_max_drop=r.get("daily_max_drop", 5),
                icon_name=r["icon_name"],
                color_hex=r["color_hex"],
                is_active=True
            )
            db.add(item)
            high_prizes.append(item)
        await db.flush()

    # 3. Sample 10 items for Normal slots
    if len(normal_prizes) >= len(NORMAL_SLOTS):
        selected_normal = random.sample(normal_prizes, len(NORMAL_SLOTS))
    else:
        selected_normal = [normal_prizes[i % len(normal_prizes)] for i in range(len(NORMAL_SLOTS))]
        random.shuffle(selected_normal)

    # 4. Sample 5 items for High slots
    if len(high_prizes) >= len(HIGH_SLOTS):
        selected_high = random.sample(high_prizes, len(HIGH_SLOTS))
    else:
        selected_high = [high_prizes[i % len(high_prizes)] for i in range(len(HIGH_SLOTS))]
        random.shuffle(selected_high)

    # Map slot_index -> Prize
    slot_to_prize: Dict[int, Any] = {}
    for i, slot in enumerate(NORMAL_SLOTS):
        slot_to_prize[slot] = selected_normal[i]
    for i, slot in enumerate(HIGH_SLOTS):
        slot_to_prize[slot] = selected_high[i]

    # 5. Fetch existing 15 Decoy & Secret slots
    d_stmt = select(SpinRewardDecoy).order_by(SpinRewardDecoy.slot_index.asc())
    d_res = await db.execute(d_stmt)
    decoy_map = {d.slot_index: d for d in d_res.scalars().all()}

    s_stmt = select(SpinRewardSecret).order_by(SpinRewardSecret.slot_index.asc())
    s_res = await db.execute(s_stmt)
    secret_map = {s.slot_index: s for s in s_res.scalars().all()}

    now_utc = datetime.utcnow()
    updated_sectors = []

    for idx in range(1, 16):
        prize = slot_to_prize[idx]
        is_high = (idx in HIGH_SLOTS)
        assigned_tier = "high" if is_high else "normal"

        # Determine weight & daily cap from prize template (Strictly preserve 0.0 weight and 0 daily cap)
        safe_weight = float(prize.default_weight if (prize.default_weight is not None and prize.default_weight >= 0.0) else (1.5 if is_high else 8.0))
        safe_daily_cap = int(prize.daily_max_drop if prize.daily_max_drop is not None else (5 if is_high else -1))
        safe_is_active = bool(prize.is_active if (hasattr(prize, "is_active") and prize.is_active is not None) else True)

        # Update or create Decoy
        decoy = decoy_map.get(idx)
        if not decoy:
            decoy = SpinRewardDecoy(slot_index=idx)
            db.add(decoy)
        decoy.title = prize.title
        decoy.reward_type = prize.reward_type
        decoy.amount = prize.amount
        decoy.tier = assigned_tier
        decoy.icon_name = prize.icon_name or "gift"
        decoy.color_hex = prize.color_hex or ("#ffd700" if is_high else "#00f0ff")
        decoy.fake_percentage = safe_weight

        # Update or create Secret
        secret = secret_map.get(idx)
        if not secret:
            secret = SpinRewardSecret(slot_index=idx)
            db.add(secret)
        secret.title = prize.title
        secret.reward_type = prize.reward_type
        secret.amount = prize.amount
        secret.tier = assigned_tier
        secret.icon_name = prize.icon_name or "gift"
        secret.color_hex = prize.color_hex or ("#ffd700" if is_high else "#00f0ff")
        secret.probability_weight = safe_weight
        secret.daily_max_drop = safe_daily_cap
        secret.current_day_drops = 0
        secret.last_drop_reset_at = now_utc
        secret.is_active = safe_is_active

        updated_sectors.append({
            "slot_index": idx,
            "title": prize.title,
            "shortName": generate_sector_short_name(prize.title, prize.reward_type, prize.amount),
            "reward_type": prize.reward_type,
            "amount": prize.amount,
            "tier": assigned_tier,
            "probability_weight": safe_weight,
            "daily_max_drop": safe_daily_cap,
            "icon_name": prize.icon_name,
            "color_hex": prize.color_hex
        })

    await db.commit()
    logger.info(f"Wheel 2-tier rotation successfully executed by [{triggered_by}]. 10 normal + 5 high sectors updated.")
    return {
        "status": "success",
        "message": "15 ta baraban sektori 2-bosqichli (10 oddiy + 5 yuqori) qolip asosida muvaffaqiyatli yangilandi!",
        "triggered_by": triggered_by,
        "timestamp": now_utc.isoformat(),
        "sectors_count": len(updated_sectors),
        "normal_slots": NORMAL_SLOTS,
        "high_slots": HIGH_SLOTS,
        "sectors": updated_sectors
    }


async def update_single_wheel_sector(
    db: AsyncSession,
    slot_index: int,
    title: Optional[str] = None,
    reward_type: Optional[str] = None,
    amount: Optional[float] = None,
    tier: Optional[str] = None,
    icon_name: Optional[str] = None,
    color_hex: Optional[str] = None,
    fake_percentage: Optional[float] = None,
    probability_weight: Optional[float] = None,
    daily_max_drop: Optional[int] = None,
    weekly_max_drop: Optional[int] = None,
    monthly_max_drop: Optional[int] = None,
    is_active: Optional[bool] = None
) -> Dict[str, Any]:
    """
    Directly update a single sector (1..15) on the live wheel.
    Guarantees both Decoy and Secret representations stay strictly synchronized!
    """
    if slot_index < 1 or slot_index > 15:
        raise ValueError(f"Sektor indeksi 1 dan 15 gacha bo'lishi kerak. Berilgan: {slot_index}")

    # Fetch Decoy
    d_stmt = select(SpinRewardDecoy).where(SpinRewardDecoy.slot_index == slot_index)
    d_res = await db.execute(d_stmt)
    decoy = d_res.scalar_one_or_none()
    if not decoy:
        decoy = SpinRewardDecoy(slot_index=slot_index)
        db.add(decoy)

    # Fetch Secret
    s_stmt = select(SpinRewardSecret).where(SpinRewardSecret.slot_index == slot_index)
    s_res = await db.execute(s_stmt)
    secret = s_res.scalar_one_or_none()
    if not secret:
        secret = SpinRewardSecret(slot_index=slot_index)
        db.add(secret)

    # Determine automatic tier based on slot index if not explicitly provided
    resolved_tier = tier or ("high" if slot_index in HIGH_SLOTS else "normal")

    if title is not None:
        decoy.title = title
        secret.title = title
    if reward_type is not None:
        decoy.reward_type = reward_type
        secret.reward_type = reward_type
    if amount is not None:
        decoy.amount = amount
        secret.amount = amount
    decoy.tier = resolved_tier
    secret.tier = resolved_tier
    if icon_name is not None:
        decoy.icon_name = icon_name
        secret.icon_name = icon_name
    if color_hex is not None:
        decoy.color_hex = color_hex
        secret.color_hex = color_hex
    if fake_percentage is not None:
        decoy.fake_percentage = fake_percentage
    if probability_weight is not None:
        secret.probability_weight = probability_weight
    if daily_max_drop is not None:
        secret.daily_max_drop = daily_max_drop
    if weekly_max_drop is not None:
        secret.weekly_max_drop = weekly_max_drop
    if monthly_max_drop is not None:
        secret.monthly_max_drop = monthly_max_drop
    if is_active is not None:
        secret.is_active = is_active

    await db.commit()
    await db.refresh(decoy)

    return {
        "status": "success",
        "message": f"#{slot_index}-baraban sektori muvaffaqiyatli yangilandi!",
        "sector": {
            "id": decoy.id,
            "slot_index": decoy.slot_index,
            "title": decoy.title,
            "reward_type": decoy.reward_type,
            "amount": decoy.amount,
            "tier": decoy.tier,
            "fake_percentage": decoy.fake_percentage,
            "icon_name": decoy.icon_name,
            "color_hex": decoy.color_hex
        }
    }
