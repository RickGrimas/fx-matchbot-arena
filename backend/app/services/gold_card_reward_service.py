import json
import logging
from datetime import datetime
from typing import Any, Dict, Optional
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.system_setting import SystemSetting
from app.models.season import Season
from app.models.season_card import SeasonCard
from app.core.cards_catalog import BASE_CARDS_CATALOG

logger = logging.getLogger("fxtdm.gold_card_reward")

KEY_GOLD_CARD_REWARD_GLOBAL = "gold_card_reward_config"
KEY_GOLD_CARD_REWARD_SEASON_PREFIX = "gold_card_reward_season_"

DEFAULT_GOLD_CARD_REWARD = {
    "card_id": 20,
    "reward_coins": 50000,
    "reward_uc": 0,
    "vip_granted": True,
    "title": "OLTIN GOLD KARTA JACKPOT!",
    "description": "Tabriklaymiz! Siz asosiy Gold Kartani ochdingiz va 50,000 FXC + VIP maqomini qo'lga kiritdingiz!",
    "extra_note": "50,000 FX Coins + VIP Maqomi"
}


class GoldCardRewardService:
    """
    Tournament & Event Gold Card Reward Service:
    - Allows Super Admins to define custom prizes for the tournament Gold Card (Coins, UC, VIP status).
    - Supports per-season overrides or global active tournament settings.
    - Synchronizes jackpot reward delivery when players hit the Gold Card in Mystery Grid.
    """

    def __init__(self):
        self._cache: Dict[str, Any] = {}
        self._cache_time: Dict[str, float] = {}

    def invalidate_cache(self):
        self._cache.clear()
        self._cache_time.clear()

    async def get_active_season_number(self, db: AsyncSession) -> int:
        """Helper to get current active tournament season number."""
        try:
            stmt = select(Season.number).where(Season.is_active == True).order_by(Season.number.desc()).limit(1)
            res = await db.execute(stmt)
            num = res.scalar()
            if num:
                return int(num)
        except Exception as e:
            logger.warning(f"Failed to query active season number: {e}")
        return 1

    async def get_gold_card_reward_config(
        self,
        db: AsyncSession,
        season_number: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Fetch Gold Card reward config for a specific season or currently active tournament.
        Falls back to global config, then system default.
        """
        import time
        now_ts = time.time()

        if season_number is None:
            season_number = await self.get_active_season_number(db)

        cache_key = f"season_{season_number}"
        if cache_key in self._cache and (now_ts - self._cache_time.get(cache_key, 0) < 30.0):
            return self._cache[cache_key]

        target_key = f"{KEY_GOLD_CARD_REWARD_SEASON_PREFIX}{season_number}"

        stmt = select(SystemSetting).where(SystemSetting.key.in_([target_key, KEY_GOLD_CARD_REWARD_GLOBAL]))
        res = await db.execute(stmt)
        rows = {r.key: r for r in res.scalars().all()}

        cfg = dict(DEFAULT_GOLD_CARD_REWARD)
        cfg["season_number"] = season_number

        # 1. Season specific override
        if target_key in rows and rows[target_key].value_json:
            try:
                parsed = json.loads(rows[target_key].value_json)
                if isinstance(parsed, dict):
                    cfg.update(parsed)
            except Exception as e:
                logger.error(f"Error parsing {target_key}: {e}")
        # 2. Or global active config
        elif KEY_GOLD_CARD_REWARD_GLOBAL in rows and rows[KEY_GOLD_CARD_REWARD_GLOBAL].value_json:
            try:
                parsed = json.loads(rows[KEY_GOLD_CARD_REWARD_GLOBAL].value_json)
                if isinstance(parsed, dict):
                    cfg.update(parsed)
            except Exception as e:
                logger.error(f"Error parsing global gold reward config: {e}")

        # Ensure correct types
        cfg["card_id"] = int(cfg.get("card_id") or 20)
        cfg["reward_coins"] = int(cfg.get("reward_coins") or 50000)
        cfg["reward_uc"] = int(cfg.get("reward_uc") or 0)
        cfg["vip_granted"] = bool(cfg.get("vip_granted", True))
        cfg["season_number"] = season_number

        # Enrich with card metadata (name, image) from SeasonCard or BaseCatalog
        try:
            cid = cfg["card_id"]
            card_stmt = select(SeasonCard).where(
                SeasonCard.season_number == season_number,
                SeasonCard.grid_position == cid
            ).limit(1)
            card_res = await db.execute(card_stmt)
            sc = card_res.scalar_one_or_none()

            if sc:
                cfg["card_name"] = sc.name_uz
                cfg["card_image"] = sc.image_url
            else:
                # Fallback to base catalog
                match_base = next((c for c in BASE_CARDS_CATALOG if c.get("id") == cid), None)
                if match_base:
                    names = match_base.get("name") or {}
                    cfg["card_name"] = names.get("uz") or match_base.get("code") or f"Karta #{cid}"
                    cfg["card_image"] = match_base.get("image") or f"/images/cards/card_{cid:02d}.png"
                else:
                    cfg["card_name"] = f"Gold Karta #{cid}"
                    cfg["card_image"] = f"/images/cards/card_{cid:02d}.png"
        except Exception as e:
            logger.warning(f"Failed to enrich gold card metadata: {e}")
            cfg["card_name"] = f"Gold Karta #{cfg['card_id']}"
            cfg["card_image"] = f"/images/cards/card_{cfg['card_id']:02d}.png"

        # Generate descriptive extra_note if missing
        bonuses = []
        if cfg["reward_coins"] > 0:
            bonuses.append(f"{cfg['reward_coins']:,} FX Coins".replace(",", " "))
        if cfg["reward_uc"] > 0:
            bonuses.append(f"{cfg['reward_uc']} UC Vaucher")
        if cfg["vip_granted"]:
            bonuses.append("VIP Maqomi")

        cfg["extra_note"] = " + ".join(bonuses) if bonuses else "Maxsus Yutuq"

        self._cache[cache_key] = cfg
        self._cache_time[cache_key] = now_ts
        return cfg

    async def save_gold_card_reward_config(
        self,
        db: AsyncSession,
        payload: Dict[str, Any],
        season_number: Optional[int] = None,
        admin_name: str = "super_admin"
    ) -> Dict[str, Any]:
        """
        Save or update Gold Card tournament reward config.
        Persists into both season-specific key and global key if active.
        """
        if season_number is None:
            season_number = await self.get_active_season_number(db)

        clean_cfg = {
            "card_id": int(payload.get("card_id") or 20),
            "reward_coins": max(0, int(payload.get("reward_coins", 50000))),
            "reward_uc": max(0, int(payload.get("reward_uc", 0))),
            "vip_granted": bool(payload.get("vip_granted", True)),
            "title": str(payload.get("title") or "OLTIN GOLD KARTA JACKPOT!").strip(),
            "description": str(payload.get("description") or "Tabriklaymiz! Siz asosiy Gold Kartani ochdingiz!").strip(),
            "season_number": season_number
        }

        # Build extra note
        bonuses = []
        if clean_cfg["reward_coins"] > 0:
            bonuses.append(f"{clean_cfg['reward_coins']:,} FX Coins".replace(",", " "))
        if clean_cfg["reward_uc"] > 0:
            bonuses.append(f"{clean_cfg['reward_uc']} UC Vaucher")
        if clean_cfg["vip_granted"]:
            bonuses.append("VIP Maqomi")
        clean_cfg["extra_note"] = " + ".join(bonuses) if bonuses else "Maxsus Yutuq"

        val_json = json.dumps(clean_cfg, ensure_ascii=False)
        target_season_key = f"{KEY_GOLD_CARD_REWARD_SEASON_PREFIX}{season_number}"

        # Update season specific key
        stmt = select(SystemSetting).where(SystemSetting.key == target_season_key)
        res = await db.execute(stmt)
        st_season = res.scalar_one_or_none()
        now = datetime.utcnow()

        if st_season:
            st_season.value_json = val_json
            st_season.updated_by = admin_name
            st_season.updated_at = now
        else:
            st_season = SystemSetting(
                key=target_season_key,
                value_json=val_json,
                description=f"Gold Card Jackpot reward configuration for Tournament Season #{season_number}",
                updated_by=admin_name,
                updated_at=now
            )
            db.add(st_season)

        # Also update global key to stay synced with active season
        stmt_glob = select(SystemSetting).where(SystemSetting.key == KEY_GOLD_CARD_REWARD_GLOBAL)
        res_glob = await db.execute(stmt_glob)
        st_glob = res_glob.scalar_one_or_none()
        if st_glob:
            st_glob.value_json = val_json
            st_glob.updated_by = admin_name
            st_glob.updated_at = now
        else:
            st_glob = SystemSetting(
                key=KEY_GOLD_CARD_REWARD_GLOBAL,
                value_json=val_json,
                description="Global active Gold Card Jackpot reward configuration",
                updated_by=admin_name,
                updated_at=now
            )
            db.add(st_glob)

        await db.commit()
        self.invalidate_cache()
        logger.info(f"Gold Card reward config updated for Season #{season_number} by {admin_name}: {clean_cfg}")
        return await self.get_gold_card_reward_config(db, season_number)


gold_card_reward_service = GoldCardRewardService()
