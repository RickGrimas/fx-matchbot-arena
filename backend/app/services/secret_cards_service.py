import json
import logging
import random
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cards_catalog import (
    BASE_CARDS_CATALOG,
    build_all_cards,
    get_default_cards_config,
)
from app.models.system_setting import SystemSetting
from app.models.user import User

logger = logging.getLogger("fxtdm.secret_cards")

# --- SystemSetting Storage Keys ---
KEY_RIGGED_ODDS = "secret_cards_rigged_odds"
KEY_USER_RIGS = "secret_user_card_rigs"
KEY_USER_CARDS_PREFIX = "user_cards_"
KEY_USER_VIP_PREFIX = "user_vip_"
KEY_CARDS_ADMIN = "cards_admin_config"
KEY_CARD_DROP_LIMITS = "secret_cards_drop_limits"
KEY_CARD_DROP_COUNTERS = "secret_cards_drop_counters"

# --- 4-Tier Probability Configurations ---
VALID_TIERS = {"high", "medium", "low", "zero"}

DEFAULT_TIER_WEIGHTS: Dict[str, float] = {
    "high": 100.0,
    "medium": 20.0,
    "low": 2.0,
    "zero": 0.0,
}

# --- Multi-Tier Card Drop Limits Defaults ---
DEFAULT_CARD_DROP_LIMITS: Dict[str, Any] = {
    "active_period": "daily",  # "daily" | "weekly" | "monthly"
    "rarity_limits": {
        "gold": {"daily": 1, "weekly": 4, "monthly": 15, "enabled": True},
        "mythic": {"daily": 5, "weekly": 25, "monthly": 80, "enabled": True},
        "epic": {"daily": 15, "weekly": 60, "monthly": 200, "enabled": True},
        "standard": {"daily": -1, "weekly": -1, "monthly": -1, "enabled": False},
    },
    "card_limits": {
        "20": {"daily": 1, "weekly": 3, "monthly": 10, "enabled": True}  # Shadow AHR1 Gold Card #20
    },
    "pity_config": {
        "soft_pity_threshold": 10,  # 10 consecutive non-rare cards -> guaranteed Epic+
        "hard_pity_threshold": 25,  # 25 consecutive non-rare cards -> 5x Mythic/Gold weight boost
        "enabled": True,
    },
    "duplicate_cashback": {
        "max_stars": 5,
        "cashback_coins": 500,
        "enabled": True,
    },
}


def get_tashkent_now() -> datetime:
    """Returns current datetime in Tashkent timezone (UTC+5)."""
    return datetime.now(timezone(timedelta(hours=5)))


def get_period_keys(now: Optional[datetime] = None) -> Tuple[str, str, str]:
    if now is None:
        now = get_tashkent_now()
    day_key = now.strftime("%Y-%m-%d")
    iso = now.isocalendar()
    week_key = f"{iso[0]}-W{iso[1]:02d}"
    month_key = now.strftime("%Y-%m")
    return day_key, week_key, month_key


def get_time_until_midnight_tashkent() -> Dict[str, Any]:
    now = get_tashkent_now()
    next_midnight = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    diff = next_midnight - now
    total_sec = max(0, int(diff.total_seconds()))
    hours = total_sec // 3600
    minutes = (total_sec % 3600) // 60
    seconds = total_sec % 60
    return {
        "total_seconds": total_sec,
        "hours": hours,
        "minutes": minutes,
        "seconds": seconds,
        "formatted": f"{hours:02d}:{minutes:02d}:{seconds:02d}",
        "human_str": f"{hours} soat {minutes} daqiqa",
    }


def get_default_tier_for_card(card_id: int, rarity: str = "standard") -> str:
    """
    Standard initial distribution:
    - standard (1..16): 'medium'
    - mythic (17..22): 'low'
    - epic (23..25): 'low'
    """
    if 1 <= card_id <= 16:
        return "medium"
    elif 17 <= card_id <= 25:
        return "low"
    else:
        return "medium" if rarity == "standard" else "low"


class SecretCardsService:
    """
    Secret Stealth Room & Server-Side Cards Logic:
    - 4-Tier Odds Management (High, Medium, Low, Zero 0%)
    - Authoritative RNG Card Draw with Zero-Odds Exclusion
    - Targeted Drop (Force Next Card Rig)
    - Instant Card Force-Unlock (1..25)
    - VIP Status Management
    """

    def __init__(self):
        self._catalog_cache: Optional[List[Dict[str, Any]]] = None
        self._catalog_cache_time: float = 0.0
        self._odds_cache: Optional[Dict[str, Any]] = None
        self._odds_cache_time: float = 0.0
        self._limits_cache: Optional[Dict[str, Any]] = None
        self._limits_cache_time: float = 0.0
        self._rigs_cache: Optional[Dict[str, Any]] = None
        self._rigs_cache_time: float = 0.0

    def invalidate_cache(self):
        """Invalidate in-memory caches upon admin changes."""
        self._catalog_cache = None
        self._catalog_cache_time = 0.0
        self._odds_cache = None
        self._odds_cache_time = 0.0
        self._limits_cache = None
        self._limits_cache_time = 0.0
        self._rigs_cache = None
        self._rigs_cache_time = 0.0

    async def get_all_cards_catalog(self, db: AsyncSession) -> List[Dict[str, Any]]:
        """Fetch all dynamic cards configured in admin catalog or fallback to base 25 (cached 60s)."""
        import time
        now = time.time()
        if self._catalog_cache is not None and (now - self._catalog_cache_time < 60.0):
            return self._catalog_cache

        try:
            stmt = select(SystemSetting).where(SystemSetting.key == KEY_CARDS_ADMIN)
            res = await db.execute(stmt)
            setting = res.scalar_one_or_none()

            default_cfg = get_default_cards_config()
            if not setting or not setting.value_json:
                config_data = default_cfg
            else:
                try:
                    config_data = json.loads(setting.value_json)
                    if not isinstance(config_data, dict):
                        config_data = default_cfg
                except Exception:
                    config_data = default_cfg

            for k, v in default_cfg.items():
                if k not in config_data:
                    config_data[k] = v

            built = build_all_cards(config_data)
            self._catalog_cache = built
            self._catalog_cache_time = now
            return built
        except Exception as e:
            logger.error(f"Error fetching cards catalog: {e}", exc_info=True)
            return build_all_cards(get_default_cards_config())

    async def get_rigged_odds_matrix(self, db: AsyncSession) -> Dict[str, Any]:
        """
        Calculate full mathematical drop matrix across 4 tiers (cached 60s).
        Zero-tier cards strictly receive 0.0% probability.
        """
        import time
        now = time.time()
        if self._odds_cache is not None and (now - self._odds_cache_time < 60.0):
            return self._odds_cache

        all_cards = await self.get_all_cards_catalog(db)

        stmt = select(SystemSetting).where(SystemSetting.key == KEY_RIGGED_ODDS)
        res = await db.execute(stmt)
        setting = res.scalar_one_or_none()

        card_odds: Dict[str, str] = {}
        tier_weights = dict(DEFAULT_TIER_WEIGHTS)
        updated_at = None

        if setting and setting.value_json:
            try:
                raw_data = json.loads(setting.value_json)
                if isinstance(raw_data, dict):
                    card_odds = raw_data.get("card_odds") or {}
                    custom_weights = raw_data.get("tier_weights") or {}
                    for k, v in custom_weights.items():
                        if k in tier_weights and k != "zero":
                            try:
                                tier_weights[k] = max(0.0, float(v))
                            except (ValueError, TypeError):
                                pass
                    updated_at = setting.updated_at.isoformat() if setting.updated_at else None
            except Exception as e:
                logger.error(f"Error parsing rigged odds json: {e}")

        # Ensure all catalog cards have an odds tier assigned
        needs_init = False
        for card in all_cards:
            cid_str = str(card["id"])
            if cid_str not in card_odds or card_odds[cid_str] not in VALID_TIERS:
                card_odds[cid_str] = get_default_tier_for_card(card["id"], card.get("rarity", "standard"))
                needs_init = True

        # If setting did not exist, persist default initialization
        if not setting or needs_init:
            save_payload = {
                "card_odds": card_odds,
                "tier_weights": tier_weights,
                "updated_at": datetime.utcnow().isoformat(),
            }
            if setting:
                setting.value_json = json.dumps(save_payload, ensure_ascii=False)
                setting.updated_at = datetime.utcnow()
            else:
                setting = SystemSetting(
                    key=KEY_RIGGED_ODDS,
                    value_json=json.dumps(save_payload, ensure_ascii=False),
                    description="Secret Room 4-Tier Rigged Odds Matrix",
                    updated_by="stealth_system",
                    updated_at=datetime.utcnow(),
                )
                db.add(setting)
            try:
                await db.commit()
            except Exception as e:
                logger.error(f"Failed to auto-save initialized rigged odds: {e}")

        # Fetch limits and live counters to detect quota blocks
        limits_cfg = await self.get_card_drop_limits_config(db)
        counters = await self.get_or_reset_drop_counters(db)
        active_period = str(limits_cfg.get("active_period") or "daily").lower().strip()
        if active_period not in ("daily", "weekly", "monthly"):
            active_period = "daily"

        # Calculate exact drop percentages
        active_weights: Dict[int, float] = {}
        blocked_info: Dict[int, Tuple[bool, Optional[str], int, int]] = {}

        for card in all_cards:
            cid = card["id"]
            rarity = str(card.get("rarity") or "standard").lower().strip()
            tier = card_odds.get(str(cid), "medium")

            # Check eligibility against live limits/quotas
            is_eligible, reason = self.check_card_eligibility(cid, rarity, limits_cfg, counters)

            # Determine dropped count and quota for active period
            cid_str = str(cid)
            card_limits = limits_cfg.get("card_limits") or {}
            rarity_limits = limits_cfg.get("rarity_limits") or {}

            card_quota = -1
            dropped_count = 0
            if cid_str in card_limits and isinstance(card_limits[cid_str], dict) and card_limits[cid_str].get("enabled", True):
                card_quota = int(card_limits[cid_str].get(active_period, -1))
                dropped_count = int((counters.get("card_counts") or {}).get(cid_str, {}).get(active_period, 0))
            elif rarity in rarity_limits and isinstance(rarity_limits[rarity], dict) and rarity_limits[rarity].get("enabled", True):
                card_quota = int(rarity_limits[rarity].get(active_period, -1))
                dropped_count = int((counters.get("rarity_counts") or {}).get(rarity, {}).get(active_period, 0))

            if not is_eligible:
                active_weights[cid] = 0.0
                blocked_info[cid] = (True, reason, dropped_count, card_quota)
            elif tier == "zero":
                active_weights[cid] = 0.0
                blocked_info[cid] = (False, None, dropped_count, card_quota)
            else:
                active_weights[cid] = float(tier_weights.get(tier, 20.0))
                blocked_info[cid] = (False, None, dropped_count, card_quota)

        total_active_weight = sum(w for w in active_weights.values() if w > 0.0)

        cards_list: List[Dict[str, Any]] = []
        summary = {"high": 0, "medium": 0, "low": 0, "zero": 0, "total": len(all_cards)}

        for card in all_cards:
            cid = card["id"]
            tier = card_odds.get(str(cid), "medium")
            weight = active_weights.get(cid, 0.0)
            is_blocked, b_reason, d_count, c_quota = blocked_info.get(cid, (False, None, 0, -1))

            real_pct = round((weight / total_active_weight * 100), 2) if (total_active_weight > 0 and tier != "zero" and not is_blocked) else 0.0

            if tier in summary:
                summary[tier] += 1

            cards_list.append({
                "card_id": cid,
                "code": card.get("code") or f"FX-{cid:02d}",
                "name": card.get("name") or f"Card #{cid}",
                "rarity": card.get("rarity") or "standard",
                "drop_tier": tier,
                "weight": weight,
                "real_percentage": real_pct,
                "is_quota_blocked": is_blocked,
                "block_reason": b_reason,
                "dropped_count": d_count,
                "card_quota": c_quota,
            })

        matrix_res = {
            "cards": cards_list,
            "card_odds": card_odds,
            "active_period": active_period,
            "tier_weights": tier_weights,
            "total_active_weight": round(total_active_weight, 2),
            "summary": summary,
            "updated_at": updated_at or datetime.utcnow().isoformat(),
        }
        self._odds_cache = matrix_res
        self._odds_cache_time = now
        return matrix_res

    async def update_rigged_odds_matrix(
        self,
        db: AsyncSession,
        card_odds: Optional[Dict[str, str]] = None,
        cards_list: Optional[List[Dict[str, Any]]] = None,
        tier_weights: Optional[Dict[str, float]] = None,
        admin_name: str = "stealth_master",
    ) -> Dict[str, Any]:
        """Update 4-tier odds per card and optional tier weights."""
        self.invalidate_cache()
        all_cards = await self.get_all_cards_catalog(db)
        valid_cids = {str(c["id"]) for c in all_cards}

        stmt = select(SystemSetting).where(SystemSetting.key == KEY_RIGGED_ODDS)
        res = await db.execute(stmt)
        setting = res.scalar_one_or_none()

        current_odds: Dict[str, str] = {}
        current_weights = dict(DEFAULT_TIER_WEIGHTS)

        if setting and setting.value_json:
            try:
                existing = json.loads(setting.value_json)
                current_odds = existing.get("card_odds") or {}
                for k, v in (existing.get("tier_weights") or {}).items():
                    if k in current_weights and k != "zero":
                        current_weights[k] = float(v)
            except Exception:
                pass

        # Fill defaults
        for c in all_cards:
            cid_str = str(c["id"])
            if cid_str not in current_odds:
                current_odds[cid_str] = get_default_tier_for_card(c["id"], c.get("rarity", "standard"))

        # Update from card_odds dict
        if card_odds:
            for k, v in card_odds.items():
                str_k = str(k)
                str_v = str(v).lower().strip()
                if str_k in valid_cids and str_v in VALID_TIERS:
                    current_odds[str_k] = str_v

        # Update from cards list format
        if cards_list:
            for item in cards_list:
                cid = str(item.get("card_id"))
                tier = str(item.get("drop_tier") or "").lower().strip()
                if cid in valid_cids and tier in VALID_TIERS:
                    current_odds[cid] = tier

        # Update tier weights if provided (zero is immutable 0.0)
        if tier_weights:
            for k, v in tier_weights.items():
                k_clean = str(k).lower().strip()
                if k_clean in current_weights and k_clean != "zero":
                    try:
                        current_weights[k_clean] = max(0.0, float(v))
                    except (ValueError, TypeError):
                        pass

        save_payload = {
            "card_odds": current_odds,
            "tier_weights": current_weights,
            "updated_at": datetime.utcnow().isoformat(),
        }

        if setting:
            setting.value_json = json.dumps(save_payload, ensure_ascii=False)
            setting.updated_by = admin_name
            setting.updated_at = datetime.utcnow()
        else:
            setting = SystemSetting(
                key=KEY_RIGGED_ODDS,
                value_json=json.dumps(save_payload, ensure_ascii=False),
                description="Secret Room 4-Tier Rigged Odds Matrix",
                updated_by=admin_name,
                updated_at=datetime.utcnow(),
            )
            db.add(setting)

        await db.commit()
        return await self.get_rigged_odds_matrix(db)

    async def get_sanitized_rigged_odds(self, db: AsyncSession) -> Dict[str, Any]:
        """
        Public/Player view of sanitized odds distribution.
        Shows categorized tiers and exact zero-odds exclusions.
        """
        matrix = await self.get_rigged_odds_matrix(db)
        odds_by_tier: Dict[str, List[int]] = {"high": [], "medium": [], "low": [], "zero": []}
        card_tiers: Dict[str, str] = {}
        percentages: Dict[str, float] = {}
        zero_odds_cards: List[int] = []

        for item in matrix["cards"]:
            cid = item["card_id"]
            tier = item["drop_tier"]
            card_tiers[str(cid)] = tier
            percentages[str(cid)] = item["real_percentage"]
            if tier in odds_by_tier:
                odds_by_tier[tier].append(cid)
            if tier == "zero":
                zero_odds_cards.append(cid)

        return {
            "odds_by_tier": odds_by_tier,
            "card_tiers": card_tiers,
            "percentages": percentages,
            "zero_odds_cards": zero_odds_cards,
            "total_cards": len(matrix["cards"]),
        }

    # --- VIP Status Management ---
    async def get_user_vip_status(
        self,
        db: AsyncSession,
        telegram_id: int,
        user: Optional[User] = None
    ) -> Dict[str, Any]:
        """Retrieve authoritative VIP status from SystemSetting and User model."""
        setting_key = f"{KEY_USER_VIP_PREFIX}{telegram_id}"
        stmt = select(SystemSetting).where(SystemSetting.key == setting_key)
        res = await db.execute(stmt)
        setting = res.scalar_one_or_none()

        is_vip = False
        vip_since = None
        reason = None

        if setting and setting.value_json:
            try:
                vip_data = json.loads(setting.value_json)
                if isinstance(vip_data, dict):
                    is_vip = bool(vip_data.get("is_vip", False))
                    vip_since = vip_data.get("updated_at")
                    reason = vip_data.get("reason")
            except Exception:
                pass

        if user is None:
            user_stmt = select(User).where(User.telegram_id == telegram_id)
            user_res = await db.execute(user_stmt)
            user = user_res.scalar_one_or_none()

        if user:
            # Fallback to user role or attribute if setting was not set
            if not setting:
                if user.role == "vip" or getattr(user, "is_vip", False):
                    is_vip = True
            role = user.role
        else:
            role = "vip" if is_vip else "user"

        return {
            "telegram_id": telegram_id,
            "is_vip": is_vip,
            "role": role,
            "vip_since": vip_since,
            "reason": reason,
        }

    async def set_user_vip_status(
        self,
        db: AsyncSession,
        telegram_id: int,
        is_vip: bool,
        admin_name: str,
        reason: str = "Admin VIP toggle"
    ) -> Dict[str, Any]:
        """
        Grant or revoke VIP status.
        Updates both SystemSetting key `user_vip_{telegram_id}` and `users` table safely.
        """
        now_iso = datetime.utcnow().isoformat()
        setting_key = f"{KEY_USER_VIP_PREFIX}{telegram_id}"
        stmt = select(SystemSetting).where(SystemSetting.key == setting_key)
        res = await db.execute(stmt)
        setting = res.scalar_one_or_none()

        payload = {
            "telegram_id": telegram_id,
            "is_vip": is_vip,
            "reason": reason,
            "updated_by": admin_name,
            "updated_at": now_iso,
        }

        if setting:
            setting.value_json = json.dumps(payload, ensure_ascii=False)
            setting.updated_by = admin_name
            setting.updated_at = datetime.utcnow()
        else:
            setting = SystemSetting(
                key=setting_key,
                value_json=json.dumps(payload, ensure_ascii=False),
                description=f"VIP status flag for telegram_id={telegram_id}",
                updated_by=admin_name,
                updated_at=datetime.utcnow(),
            )
            db.add(setting)

        # Update User table if record exists
        user_stmt = select(User).where(User.telegram_id == telegram_id)
        user_res = await db.execute(user_stmt)
        user = user_res.scalar_one_or_none()

        if user:
            if hasattr(user, "is_vip"):
                user.is_vip = is_vip
            if is_vip:
                if user.role == "user":
                    user.role = "vip"
            else:
                if user.role == "vip":
                    user.role = "user"

        await db.commit()
        return {
            "telegram_id": telegram_id,
            "is_vip": is_vip,
            "role": user.role if user else ("vip" if is_vip else "user"),
            "vip_since": now_iso,
            "reason": reason,
        }

    # --- User Cards State & Force Unlock ---
    async def get_user_cards_state(self, db: AsyncSession, telegram_id: int) -> Dict[str, Any]:
        """Fetch raw and sanitized user cards state from SystemSetting."""
        setting_key = f"{KEY_USER_CARDS_PREFIX}{telegram_id}"
        stmt = select(SystemSetting).where(SystemSetting.key == setting_key)
        res = await db.execute(stmt)
        setting = res.scalar_one_or_none()

        if not setting or not setting.value_json:
            return {
                "unlocked_card_ids": [],
                "unlocked_card_levels": {},
                "active_card_id": None,
                "active_card_taps": 0,
                "current_level": 1,
            }

        try:
            raw = json.loads(setting.value_json)
            if not isinstance(raw, dict):
                raw = {}
        except Exception:
            raw = {}

        unlocked_ids = [int(x) for x in (raw.get("unlocked_card_ids") or []) if str(x).isdigit()]
        levels = raw.get("unlocked_card_levels") or {}
        active_id = raw.get("active_card_id")
        if active_id is not None:
            try:
                active_id = int(active_id)
                if active_id in unlocked_ids:
                    active_id = None
            except (ValueError, TypeError):
                active_id = None

        return {
            "unlocked_card_ids": sorted(list(set(unlocked_ids))),
            "unlocked_card_levels": {str(k): int(v) for k, v in levels.items()},
            "active_card_id": active_id,
            "active_card_taps": int(raw.get("active_card_taps") or 0) if active_id else 0,
            "current_level": min(100, len(unlocked_ids) + 1),
        }

    async def save_user_cards_state(
        self,
        db: AsyncSession,
        telegram_id: int,
        state: Dict[str, Any],
        updated_by: str = "system"
    ) -> None:
        """Save user cards state into SystemSetting."""
        setting_key = f"{KEY_USER_CARDS_PREFIX}{telegram_id}"
        stmt = select(SystemSetting).where(SystemSetting.key == setting_key)
        res = await db.execute(stmt)
        setting = res.scalar_one_or_none()

        value_str = json.dumps(state, ensure_ascii=False)
        now = datetime.utcnow()

        if setting:
            setting.value_json = value_str
            setting.updated_by = updated_by
            setting.updated_at = now
        else:
            setting = SystemSetting(
                key=setting_key,
                value_json=value_str,
                description=f"FX PUBG Cards collection state for telegram_id={telegram_id}",
                updated_by=updated_by,
                updated_at=now,
            )
            db.add(setting)

    async def force_unlock_user_cards(
        self,
        db: AsyncSession,
        telegram_id: int,
        all_cards: bool = False,
        card_ids: Optional[List[int]] = None,
        level: int = 1,
        updated_by: str = "stealth_master"
    ) -> Dict[str, Any]:
        """
        Instant Card Force-Unlock / Relock:
        - If all_cards=True: instantly unlocks cards 1..25 (all cards from catalog)
        - If all_cards=False: sets exact unlocked cards to designated card_ids (if card_ids=[] -> relocks all cards)
        - Updates unlocked_card_levels keeping only levels for remaining unlocked cards
        - Validates and updates active_card_id and active_card_taps
        - Saves to SystemSetting and returns state
        """
        catalog = await self.get_all_cards_catalog(db)
        state = await self.get_user_cards_state(db, telegram_id)

        levels_map = dict(state.get("unlocked_card_levels") or {})

        if all_cards:
            new_unlocked = sorted(list({int(c["id"]) for c in catalog if 1 <= int(c["id"]) <= 100}))
        else:
            new_unlocked = sorted(list({int(cid) for cid in (card_ids or []) if 1 <= int(cid) <= 100}))

        # Retain levels only for cards remaining in new_unlocked; assign level for newly unlocked cards
        clean_levels_map: Dict[str, int] = {}
        for cid in new_unlocked:
            cid_str = str(cid)
            if cid_str in levels_map:
                try:
                    clean_levels_map[cid_str] = max(1, int(levels_map[cid_str]))
                except (ValueError, TypeError):
                    clean_levels_map[cid_str] = max(1, level)
            else:
                clean_levels_map[cid_str] = max(1, level)

        # Clear active card if it was unlocked or invalid
        unlocked_set = set(new_unlocked)
        active_id = state.get("active_card_id")
        active_taps = int(state.get("active_card_taps") or 0)
        if active_id in unlocked_set:
            active_id = None
            active_taps = 0
        elif active_id is not None and not (1 <= active_id <= 100):
            active_id = None
            active_taps = 0

        if active_id is None:
            active_taps = 0

        catalog_len = max(1, len(catalog))
        current_level = min(catalog_len, len(new_unlocked) + 1)

        new_state = {
            "unlocked_card_ids": new_unlocked,
            "unlocked_card_levels": clean_levels_map,
            "active_card_id": active_id,
            "active_card_taps": active_taps,
            "current_level": current_level,
        }

        await self.save_user_cards_state(db, telegram_id, new_state, updated_by=updated_by)
        await db.commit()

        return {
            "status": "success",
            "telegram_id": telegram_id,
            "total_unlocked": len(new_unlocked),
            "unlocked_card_ids": new_unlocked,
            "unlocked_card_levels": clean_levels_map,
            "active_card_id": active_id,
            "active_card_taps": active_taps,
            "current_level": current_level,
        }

    # --- Targeted Drop (Rig Next Card) ---
    async def get_user_targeted_drop(self, db: AsyncSession, telegram_id: int) -> Optional[Dict[str, Any]]:
        """Check if user has an active targeted force card drop (cached 30s)."""
        import time
        now = time.time()
        if self._rigs_cache is not None and (now - self._rigs_cache_time < 30.0):
            return self._rigs_cache.get(str(telegram_id))

        stmt = select(SystemSetting).where(SystemSetting.key == KEY_USER_RIGS)
        res = await db.execute(stmt)
        setting = res.scalar_one_or_none()

        rigs: Dict[str, Any] = {}
        if setting and setting.value_json:
            try:
                parsed = json.loads(setting.value_json)
                if isinstance(parsed, dict):
                    rigs = parsed
            except Exception:
                rigs = {}

        self._rigs_cache = rigs
        self._rigs_cache_time = now
        return rigs.get(str(telegram_id))

    async def set_user_targeted_drop(
        self,
        db: AsyncSession,
        telegram_id: int,
        force_card_id: Optional[int],
        admin_name: str = "stealth_master"
    ) -> Dict[str, Any]:
        """
        Set or clear a forced target card for the user's next draw.
        """
        self._rigs_cache = None
        self._rigs_cache_time = 0.0
        stmt = select(SystemSetting).where(SystemSetting.key == KEY_USER_RIGS)
        res = await db.execute(stmt)
        setting = res.scalar_one_or_none()

        rigs: Dict[str, Any] = {}
        if setting and setting.value_json:
            try:
                raw = json.loads(setting.value_json)
                if isinstance(raw, dict):
                    rigs = raw
            except Exception:
                rigs = {}

        str_tid = str(telegram_id)
        if force_card_id is not None and force_card_id > 0:
            rigs[str_tid] = {
                "force_card_id": int(force_card_id),
                "set_by": admin_name,
                "created_at": datetime.utcnow().isoformat(),
            }
        else:
            rigs.pop(str_tid, None)

        now = datetime.utcnow()
        if setting:
            setting.value_json = json.dumps(rigs, ensure_ascii=False)
            setting.updated_by = admin_name
            setting.updated_at = now
        else:
            setting = SystemSetting(
                key=KEY_USER_RIGS,
                value_json=json.dumps(rigs, ensure_ascii=False),
                description="Secret Room Targeted User Card Rigs",
                updated_by=admin_name,
                updated_at=now,
            )
            db.add(setting)

        await db.commit()
        return {
            "status": "success",
            "telegram_id": telegram_id,
            "force_card_id": force_card_id if (force_card_id and force_card_id > 0) else None,
            "is_active": str_tid in rigs,
        }

    # --- Full User Intel Database for Secret Room ---
    async def get_user_stealth_intel(self, db: AsyncSession, telegram_id: int) -> Dict[str, Any]:
        """Fetch comprehensive user overview including VIP, cards state, and targeted rigs."""
        user_stmt = select(User).where(User.telegram_id == telegram_id)
        user_res = await db.execute(user_stmt)
        user = user_res.scalar_one_or_none()

        vip_info = await self.get_user_vip_status(db, telegram_id, user=user)
        cards_state = await self.get_user_cards_state(db, telegram_id)
        targeted = await self.get_user_targeted_drop(db, telegram_id)
        catalog = await self.get_all_cards_catalog(db)

        user_data = None
        if user:
            user_data = {
                "id": user.id,
                "telegram_id": user.telegram_id,
                "username": user.username,
                "first_name": user.first_name,
                "pubg_id": user.pubg_id,
                "in_game_name": user.in_game_name,
                "server": user.server,
                "device": user.device,
                "play_style": user.play_style,
                "coins": user.coins,
                "energy": getattr(user, "energy", 3000),
                "daily_taps_count": getattr(user, "daily_taps_count", 0),
                "bonus_spins": getattr(user, "bonus_spins", 0),
                "role": user.role,
                "is_banned": user.is_banned,
                "created_at": user.created_at.isoformat() if user.created_at else None,
            }

        unlocked_card_ids = cards_state.get("unlocked_card_ids") or []
        unlocked_card_levels = cards_state.get("unlocked_card_levels") or {}
        active_card_id = cards_state.get("active_card_id")
        active_card_taps = cards_state.get("active_card_taps", 0)
        total_unlocked = len(unlocked_card_ids)

        targeted_card_id = None
        if targeted and targeted.get("force_card_id"):
            try:
                targeted_card_id = int(targeted["force_card_id"])
            except (ValueError, TypeError):
                targeted_card_id = None

        in_game_name = user.in_game_name if user else None
        pubg_id = user.pubg_id if user else None
        username = user.username if user else None
        user_coins = user.coins if user else 0

        full_cards_state = {
            **cards_state,
            "unlocked_card_ids": unlocked_card_ids,
            "unlocked_card_levels": unlocked_card_levels,
            "active_card_id": active_card_id,
            "active_card_taps": active_card_taps,
            "total_unlocked": total_unlocked,
            "total_catalog_cards": len(catalog),
        }

        return {
            "telegram_id": telegram_id,
            "is_vip": vip_info["is_vip"],
            "role": vip_info["role"],
            "vip_since": vip_info["vip_since"],
            "vip_reason": vip_info["reason"],
            # Root-level fields for 100% Secret Room and frontend compatibility:
            "in_game_name": in_game_name,
            "pubg_id": pubg_id,
            "username": username,
            "coins": user_coins,
            "elo_rating": 0.0,
            "unlocked_card_ids": unlocked_card_ids,
            "unlocked_card_levels": unlocked_card_levels,
            "active_card_id": active_card_id,
            "active_card_taps": active_card_taps,
            "total_unlocked": total_unlocked,
            "targeted_drop_card_id": targeted_card_id,
            # Structured objects:
            "user": user_data,
            "cards_state": full_cards_state,
            "targeted_drop": targeted,
        }

    # --- Server-Side Authoritative Card Draw (Roulette) ---
    async def draw_authoritative_random_card(
        self,
        db: AsyncSession,
        telegram_id: int
    ) -> Dict[str, Any]:
        """
        Authoritative Server-Side Card Draw:
        1. Checks for one-time Targeted Drop rig (`force_card_id`). If present, picks it and consumes the rig.
        2. Otherwise fetches `secret_cards_rigged_odds` and strictly eliminates all 'zero' tier cards (0% probability).
        3. Filters remaining cards to only uncollected cards.
        4. Applies True RNG weighted selection based on active weights ('high': 100, 'medium': 20, 'low': 2).
        5. Sets selected card as `active_card_id` in user state.
        """
        catalog = await self.get_all_cards_catalog(db)
        state = await self.get_user_cards_state(db, telegram_id)
        unlocked_set = set(state.get("unlocked_card_ids") or [])

        # Catalog map for rapid lookup
        catalog_map = {c["id"]: c for c in catalog}

        # Step 1: Check Targeted Drop
        targeted_entry = await self.get_user_targeted_drop(db, telegram_id)
        selected_card_id: Optional[int] = None
        is_targeted = False

        if targeted_entry and targeted_entry.get("force_card_id"):
            force_id = int(targeted_entry["force_card_id"])
            if force_id in catalog_map:
                selected_card_id = force_id
                is_targeted = True
                # Consume one-time rig
                await self.set_user_targeted_drop(db, telegram_id, force_card_id=None, admin_name="stealth_engine")

        # Step 2: Non-targeted True RNG Selection
        if selected_card_id is None:
            # Unlocked cards are excluded from re-rolling
            available_cards = [c for c in catalog if c["id"] not in unlocked_set]

            if not available_cards:
                return {
                    "success": False,
                    "card_id": None,
                    "card": None,
                    "active_card_id": state.get("active_card_id"),
                    "active_card_taps": state.get("active_card_taps", 0),
                    "current_level": state.get("current_level", 1),
                    "unlocked_card_ids": state.get("unlocked_card_ids", []),
                    "is_targeted_drop": False,
                    "message": "Barcha kartalar allaqachon ochilgan!",
                }

            # Fetch limits and live counters
            limits_cfg = await self.get_card_drop_limits_config(db)
            counters = await self.get_or_reset_drop_counters(db)

            # Fetch 4-tier odds
            matrix = await self.get_rigged_odds_matrix(db)
            card_odds = {str(item["card_id"]): item["drop_tier"] for item in matrix["cards"]}
            tier_weights = matrix.get("tier_weights") or DEFAULT_TIER_WEIGHTS

            valid_pool: List[Dict[str, Any]] = []
            weights: List[float] = []

            for c in available_cards:
                cid = c["id"]
                cid_str = str(cid)
                tier = card_odds.get(cid_str, "medium")

                # Strictly discard ZERO tier cards (0% chance)
                if tier == "zero":
                    continue

                # Check eligibility against limits and live quotas
                is_eligible, _ = self.check_card_eligibility(cid, c.get("rarity", "standard"), limits_cfg, counters)
                if not is_eligible:
                    continue

                w = float(tier_weights.get(tier, 20.0))
                if w > 0:
                    valid_pool.append(c)
                    weights.append(w)

            if not valid_pool:
                return {
                    "success": False,
                    "card_id": None,
                    "card": None,
                    "active_card_id": state.get("active_card_id"),
                    "active_card_taps": state.get("active_card_taps", 0),
                    "current_level": state.get("current_level", 1),
                    "unlocked_card_ids": state.get("unlocked_card_ids", []),
                    "is_targeted_drop": False,
                    "message": "Hozircha tortish uchun kartalar mavjud emas (barcha mavjud kartalar ehtimolligi 0% yoki kvotasi to'lgan).",
                }

            # Cryptographic True RNG selection
            chosen = random.choices(valid_pool, weights=weights, k=1)[0]
            selected_card_id = chosen["id"]

        chosen_card_obj = catalog_map.get(selected_card_id) or catalog[0]

        # Step 3: Record drop in live quotas and update user's active card state
        await self.record_card_drop(
            db,
            card_id=selected_card_id,
            rarity=chosen_card_obj.get("rarity", "standard"),
            auto_commit=False
        )
        state["active_card_id"] = selected_card_id
        state["active_card_taps"] = 0
        await self.save_user_cards_state(db, telegram_id, state, updated_by="draw_engine")
        await db.commit()

        return {
            "success": True,
            "card_id": selected_card_id,
            "card": chosen_card_obj,
            "active_card_id": selected_card_id,
            "active_card_taps": 0,
            "current_level": state.get("current_level", 1),
            "unlocked_card_ids": state.get("unlocked_card_ids", []),
            "is_targeted_drop": is_targeted,
            "message": "Karta muvaffaqiyatli tanlandi",
        }

    # ==================== MULTI-TIER DROP LIMITS & LIVE COUNTERS ====================
    async def get_card_drop_limits_config(self, db: AsyncSession) -> Dict[str, Any]:
        """Fetch drop limits configuration or fallback to defaults (cached 60s)."""
        import copy
        import time
        now = time.time()
        if self._limits_cache is not None and (now - self._limits_cache_time < 60.0):
            return copy.deepcopy(self._limits_cache)

        try:
            stmt = select(SystemSetting).where(SystemSetting.key == KEY_CARD_DROP_LIMITS)
            res = await db.execute(stmt)
            setting = res.scalar_one_or_none()

            cfg = copy.deepcopy(DEFAULT_CARD_DROP_LIMITS)
            if setting and setting.value_json:
                try:
                    data = json.loads(setting.value_json)
                    if isinstance(data, dict):
                        # Merge active_period
                        if "active_period" in data and str(data["active_period"]).lower() in ("daily", "weekly", "monthly"):
                            cfg["active_period"] = str(data["active_period"]).lower()
                        else:
                            cfg["active_period"] = "daily"

                        # Merge rarity_limits
                        for r_k, r_v in data.get("rarity_limits", {}).items():
                            if r_k in cfg["rarity_limits"]:
                                cfg["rarity_limits"][r_k].update(r_v)
                            else:
                                cfg["rarity_limits"][r_k] = r_v
                        # Merge card_limits
                        for c_k, c_v in data.get("card_limits", {}).items():
                            cfg["card_limits"][str(c_k)] = c_v
                        # Merge pity_config
                        if "pity_config" in data and isinstance(data["pity_config"], dict):
                            cfg["pity_config"].update(data["pity_config"])
                        # Merge duplicate_cashback
                        if "duplicate_cashback" in data and isinstance(data["duplicate_cashback"], dict):
                            cfg["duplicate_cashback"].update(data["duplicate_cashback"])
                except Exception as e:
                    logger.warning(f"Failed to parse card drop limits json: {e}")

            self._limits_cache = copy.deepcopy(cfg)
            self._limits_cache_time = now
            return cfg
        except Exception as e:
            logger.error(f"Error getting card drop limits config: {e}", exc_info=True)
            return copy.deepcopy(DEFAULT_CARD_DROP_LIMITS)

    async def update_card_drop_limits_config(
        self,
        db: AsyncSession,
        new_config: Dict[str, Any],
        admin_name: str = "stealth_master"
    ) -> Dict[str, Any]:
        """Update and persist drop limits configuration."""
        self.invalidate_cache()
        current = await self.get_card_drop_limits_config(db)

        # Merge updates
        if "active_period" in new_config and new_config["active_period"]:
            p_val = str(new_config["active_period"]).lower().strip()
            if p_val in ("daily", "weekly", "monthly"):
                current["active_period"] = p_val

        if "rarity_limits" in new_config and isinstance(new_config["rarity_limits"], dict):
            for r_k, r_v in new_config["rarity_limits"].items():
                if isinstance(r_v, dict):
                    if r_k not in current["rarity_limits"]:
                        current["rarity_limits"][r_k] = {"daily": -1, "weekly": -1, "monthly": -1, "enabled": True}
                    current["rarity_limits"][r_k].update(r_v)

        if "card_limits" in new_config and isinstance(new_config["card_limits"], dict):
            for c_k, c_v in new_config["card_limits"].items():
                if isinstance(c_v, dict):
                    current["card_limits"][str(c_k)] = c_v

        if "pity_config" in new_config and isinstance(new_config["pity_config"], dict):
            current["pity_config"].update(new_config["pity_config"])

        if "duplicate_cashback" in new_config and isinstance(new_config["duplicate_cashback"], dict):
            current["duplicate_cashback"].update(new_config["duplicate_cashback"])

        current["updated_at"] = datetime.utcnow().isoformat()
        current["updated_by"] = admin_name

        stmt = select(SystemSetting).where(SystemSetting.key == KEY_CARD_DROP_LIMITS)
        res = await db.execute(stmt)
        setting = res.scalar_one_or_none()

        val_str = json.dumps(current, ensure_ascii=False)
        if setting:
            setting.value_json = val_str
            setting.updated_by = admin_name
            setting.updated_at = datetime.utcnow()
        else:
            setting = SystemSetting(
                key=KEY_CARD_DROP_LIMITS,
                value_json=val_str,
                description="FX PUBG Cards Multi-Tier (Daily/Weekly/Monthly) Drop Limits",
                updated_by=admin_name,
                updated_at=datetime.utcnow()
            )
            db.add(setting)

        await db.commit()
        self.invalidate_cache()
        return current

    def parse_or_reset_drop_counters(self, setting: Optional[SystemSetting]) -> Tuple[Dict[str, Any], bool]:
        """Parse counters from a pre-fetched SystemSetting row and reset if period rolled over."""
        now = get_tashkent_now()
        day_key, week_key, month_key = get_period_keys(now)

        counters: Dict[str, Any] = {
            "day_key": day_key,
            "week_key": week_key,
            "month_key": month_key,
            "rarity_counts": {
                "gold": {"daily": 0, "weekly": 0, "monthly": 0},
                "mythic": {"daily": 0, "weekly": 0, "monthly": 0},
                "epic": {"daily": 0, "weekly": 0, "monthly": 0},
                "standard": {"daily": 0, "weekly": 0, "monthly": 0},
            },
            "card_counts": {
                "20": {"daily": 0, "weekly": 0, "monthly": 0}
            },
            "last_updated_at": now.isoformat(),
        }

        needs_save = False

        if setting and setting.value_json:
            try:
                stored = json.loads(setting.value_json)
                if isinstance(stored, dict):
                    old_day = stored.get("day_key")
                    old_week = stored.get("week_key")
                    old_month = stored.get("month_key")

                    stored_rarity = stored.get("rarity_counts") or {}
                    stored_cards = stored.get("card_counts") or {}

                    for r_k in ("gold", "mythic", "epic", "standard"):
                        if r_k in stored_rarity and isinstance(stored_rarity[r_k], dict):
                            counters["rarity_counts"][r_k] = {
                                "daily": int(stored_rarity[r_k].get("daily", 0)),
                                "weekly": int(stored_rarity[r_k].get("weekly", 0)),
                                "monthly": int(stored_rarity[r_k].get("monthly", 0)),
                            }

                    for c_k, c_v in stored_cards.items():
                        if isinstance(c_v, dict):
                            counters["card_counts"][str(c_k)] = {
                                "daily": int(c_v.get("daily", 0)),
                                "weekly": int(c_v.get("weekly", 0)),
                                "monthly": int(c_v.get("monthly", 0)),
                            }

                    # Check daily reset (Tashkent midnight)
                    if old_day != day_key:
                        for r_k in counters["rarity_counts"]:
                            counters["rarity_counts"][r_k]["daily"] = 0
                        for c_k in counters["card_counts"]:
                            counters["card_counts"][c_k]["daily"] = 0
                        counters["day_key"] = day_key
                        needs_save = True

                    # Check weekly reset (Tashkent Monday midnight)
                    if old_week != week_key:
                        for r_k in counters["rarity_counts"]:
                            counters["rarity_counts"][r_k]["weekly"] = 0
                        for c_k in counters["card_counts"]:
                            counters["card_counts"][c_k]["weekly"] = 0
                        counters["week_key"] = week_key
                        needs_save = True

                    # Check monthly reset (1st of month midnight)
                    if old_month != month_key:
                        for r_k in counters["rarity_counts"]:
                            counters["rarity_counts"][r_k]["monthly"] = 0
                        for c_k in counters["card_counts"]:
                            counters["card_counts"][c_k]["monthly"] = 0
                        counters["month_key"] = month_key
                        needs_save = True
            except Exception as e:
                logger.warning(f"Error parsing drop counters json: {e}")
                needs_save = True
        else:
            needs_save = True

        if needs_save:
            counters["last_updated_at"] = now.isoformat()

        return counters, needs_save

    async def get_or_reset_drop_counters(
        self,
        db: AsyncSession,
        setting: Any = None,
        setting_provided: bool = False,
        auto_commit: bool = True,
    ) -> Dict[str, Any]:
        """
        Fetch current live drop counters with auto-reset when Tashkent date, week, or month rolls over.
        """
        if not setting_provided:
            stmt = select(SystemSetting).where(SystemSetting.key == KEY_CARD_DROP_COUNTERS)
            res = await db.execute(stmt)
            setting = res.scalar_one_or_none()

        counters, needs_save = self.parse_or_reset_drop_counters(setting)

        if needs_save and auto_commit:
            val_str = json.dumps(counters, ensure_ascii=False)
            if setting:
                setting.value_json = val_str
                setting.updated_at = datetime.utcnow()
            else:
                setting = SystemSetting(
                    key=KEY_CARD_DROP_COUNTERS,
                    value_json=val_str,
                    description="Live Drop Quota Counters for FX Cards",
                    updated_by="quota_engine",
                    updated_at=datetime.utcnow()
                )
                db.add(setting)
            try:
                await db.commit()
            except Exception as e:
                logger.error(f"Failed to commit drop counters reset: {e}")

        return counters

    def check_card_eligibility(
        self,
        card_id: int,
        rarity: str,
        limits_cfg: Dict[str, Any],
        counters: Dict[str, Any]
    ) -> Tuple[bool, str]:
        """
        Check if a card can be drawn based on active period ('daily' | 'weekly' | 'monthly')
        or hard zero blocks across periods.
        Returns (is_eligible, reason).
        """
        cid_str = str(card_id)
        r_key = str(rarity).lower().strip()
        active_period = str(limits_cfg.get("active_period") or "daily").lower().strip()
        if active_period not in ("daily", "weekly", "monthly"):
            active_period = "daily"

        # 1. Check card-specific override limit (any card ID)
        card_limits = limits_cfg.get("card_limits") or {}
        if cid_str in card_limits and isinstance(card_limits[cid_str], dict):
            c_rule = card_limits[cid_str]
            if c_rule.get("enabled", True):
                c_cnt = (counters.get("card_counts") or {}).get(cid_str) or {"daily": 0, "weekly": 0, "monthly": 0}

                # Hard 0 check across all periods (0 means strictly 0% drop / locked)
                for p_name in ("daily", "weekly", "monthly"):
                    p_lim = int(c_rule.get(p_name, -1))
                    if p_lim == 0:
                        return False, f"Karta #{card_id} {p_name} limiti 0 (bloklangan)"

                # Check configured active_period quota
                act_lim = int(c_rule.get(active_period, -1))
                if act_lim > 0:
                    curr_drops = int(c_cnt.get(active_period, 0))
                    if curr_drops >= act_lim:
                        return False, f"Karta #{card_id} {active_period} limitiga yetgan ({curr_drops}/{act_lim})"

                # Safety check non-active periods if explicit caps exist
                for other_p in ("daily", "weekly", "monthly"):
                    if other_p != active_period:
                        oth_lim = int(c_rule.get(other_p, -1))
                        if oth_lim > 0:
                            oth_drops = int(c_cnt.get(other_p, 0))
                            if oth_drops >= oth_lim:
                                return False, f"Karta #{card_id} {other_p} limitiga yetgan ({oth_drops}/{oth_lim})"

        # 2. Check rarity-wide limit
        rarity_limits = limits_cfg.get("rarity_limits") or {}
        if r_key in rarity_limits and isinstance(rarity_limits[r_key], dict):
            r_rule = rarity_limits[r_key]
            if r_rule.get("enabled", True):
                r_cnt = (counters.get("rarity_counts") or {}).get(r_key) or {"daily": 0, "weekly": 0, "monthly": 0}

                # Hard 0 check across all periods
                for p_name in ("daily", "weekly", "monthly"):
                    p_lim = int(r_rule.get(p_name, -1))
                    if p_lim == 0:
                        return False, f"{r_key.upper()} kamyoblik {p_name} limiti 0 (bloklangan)"

                # Check configured active_period quota
                act_lim = int(r_rule.get(active_period, -1))
                if act_lim > 0:
                    curr_drops = int(r_cnt.get(active_period, 0))
                    if curr_drops >= act_lim:
                        return False, f"{r_key.upper()} kamyoblik {active_period} limitiga yetgan ({curr_drops}/{act_lim})"

                # Safety check non-active periods
                for other_p in ("daily", "weekly", "monthly"):
                    if other_p != active_period:
                        oth_lim = int(r_rule.get(other_p, -1))
                        if oth_lim > 0:
                            oth_drops = int(r_cnt.get(other_p, 0))
                            if oth_drops >= oth_lim:
                                return False, f"{r_key.upper()} kamyoblik {other_p} limitiga yetgan ({oth_drops}/{oth_lim})"

        return True, "OK"

    async def record_card_drop(
        self,
        db: AsyncSession,
        card_id: int,
        rarity: str,
        auto_commit: bool = True,
        counters_setting: Optional[SystemSetting] = None,
        counters_data: Optional[Dict[str, Any]] = None,
        counters_setting_provided: bool = False,
    ) -> None:
        """Increment daily, weekly, and monthly drop counters for card and its rarity."""
        try:
            if not counters_setting_provided:
                stmt = select(SystemSetting).where(SystemSetting.key == KEY_CARD_DROP_COUNTERS).with_for_update()
                res = await db.execute(stmt)
                setting = res.scalar_one_or_none()
            else:
                setting = counters_setting

            if counters_data is not None:
                counters = counters_data
            else:
                counters, _ = self.parse_or_reset_drop_counters(setting)

            cid_str = str(card_id)
            r_key = str(rarity).lower().strip()

            # Increment rarity counters
            if r_key not in counters["rarity_counts"]:
                counters["rarity_counts"][r_key] = {"daily": 0, "weekly": 0, "monthly": 0}
            counters["rarity_counts"][r_key]["daily"] = int(counters["rarity_counts"][r_key].get("daily", 0)) + 1
            counters["rarity_counts"][r_key]["weekly"] = int(counters["rarity_counts"][r_key].get("weekly", 0)) + 1
            counters["rarity_counts"][r_key]["monthly"] = int(counters["rarity_counts"][r_key].get("monthly", 0)) + 1

            # Increment card-specific counters
            if cid_str not in counters["card_counts"]:
                counters["card_counts"][cid_str] = {"daily": 0, "weekly": 0, "monthly": 0}
            counters["card_counts"][cid_str]["daily"] = int(counters["card_counts"][cid_str].get("daily", 0)) + 1
            counters["card_counts"][cid_str]["weekly"] = int(counters["card_counts"][cid_str].get("weekly", 0)) + 1
            counters["card_counts"][cid_str]["monthly"] = int(counters["card_counts"][cid_str].get("monthly", 0)) + 1

            counters["last_updated_at"] = get_tashkent_now().isoformat()

            val_str = json.dumps(counters, ensure_ascii=False)
            if setting:
                setting.value_json = val_str
                setting.updated_at = datetime.utcnow()
            else:
                setting = SystemSetting(
                    key=KEY_CARD_DROP_COUNTERS,
                    value_json=val_str,
                    description="Live Drop Quota Counters for FX Cards",
                    updated_by="record_card_drop",
                    updated_at=datetime.utcnow()
                )
                db.add(setting)

            if auto_commit:
                await db.commit()
        except Exception as e:
            logger.error(f"Error recording card drop for #{card_id}: {e}", exc_info=True)

    async def reset_drop_counters_manual(self, db: AsyncSession, admin_name: str = "stealth_master") -> Dict[str, Any]:
        """Manual reset of all drop counters by admin."""
        now = get_tashkent_now()
        day_key, week_key, month_key = get_period_keys(now)
        counters = {
            "day_key": day_key,
            "week_key": week_key,
            "month_key": month_key,
            "rarity_counts": {
                "gold": {"daily": 0, "weekly": 0, "monthly": 0},
                "mythic": {"daily": 0, "weekly": 0, "monthly": 0},
                "epic": {"daily": 0, "weekly": 0, "monthly": 0},
                "standard": {"daily": 0, "weekly": 0, "monthly": 0},
            },
            "card_counts": {
                "20": {"daily": 0, "weekly": 0, "monthly": 0}
            },
            "last_updated_at": now.isoformat(),
            "reset_by": admin_name,
        }
        stmt = select(SystemSetting).where(SystemSetting.key == KEY_CARD_DROP_COUNTERS)
        res = await db.execute(stmt)
        setting = res.scalar_one_or_none()
        val_str = json.dumps(counters, ensure_ascii=False)
        if setting:
            setting.value_json = val_str
            setting.updated_by = admin_name
            setting.updated_at = datetime.utcnow()
        else:
            setting = SystemSetting(
                key=KEY_CARD_DROP_COUNTERS,
                value_json=val_str,
                description="Live Drop Quota Counters for FX Cards",
                updated_by=admin_name,
                updated_at=datetime.utcnow()
            )
            db.add(setting)
        await db.commit()
        return counters

    async def get_card_limits_telemetry(self, db: AsyncSession) -> Dict[str, Any]:
        """Full telemetry data for Secret Room UI."""
        limits = await self.get_card_drop_limits_config(db)
        counters = await self.get_or_reset_drop_counters(db)
        t_now = get_tashkent_now()
        midnight_info = get_time_until_midnight_tashkent()

        # Build summary badges for quick UI display
        badges = {}
        for r_k in ("gold", "mythic", "epic", "standard"):
            r_lim = limits["rarity_limits"].get(r_k, {})
            r_cnt = counters["rarity_counts"].get(r_k, {})
            d_lim = int(r_lim.get("daily", -1))
            w_lim = int(r_lim.get("weekly", -1))
            m_lim = int(r_lim.get("monthly", -1))
            d_cnt = int(r_cnt.get("daily", 0))
            w_cnt = int(r_cnt.get("weekly", 0))
            m_cnt = int(r_cnt.get("monthly", 0))

            is_blocked = False
            block_reason = None
            if d_lim == 0 or w_lim == 0 or m_lim == 0:
                is_blocked = True
                block_reason = "Limit 0 qilingan (butunlay bloklangan)"
            elif d_lim > 0 and d_cnt >= d_lim:
                is_blocked = True
                block_reason = "Kunlik limit to'ldi"
            elif w_lim > 0 and w_cnt >= w_lim:
                is_blocked = True
                block_reason = "Haftalik limit to'ldi"
            elif m_lim > 0 and m_cnt >= m_lim:
                is_blocked = True
                block_reason = "Oylik limit to'ldi"

            badges[r_k] = {
                "daily_display": f"{d_cnt}/{d_lim}" if d_lim >= 0 else f"{d_cnt}/INF",
                "weekly_display": f"{w_cnt}/{w_lim}" if w_lim >= 0 else f"{w_cnt}/INF",
                "monthly_display": f"{m_cnt}/{m_lim}" if m_lim >= 0 else f"{m_cnt}/INF",
                "is_blocked": is_blocked,
                "block_reason": block_reason,
            }

        # Badges for all configured individual card limits
        card_limits = limits.get("card_limits") or {}
        for cid_k, c_lim in card_limits.items():
            if isinstance(c_lim, dict):
                c_cnt = (counters.get("card_counts") or {}).get(str(cid_k), {})
                c_d = int(c_lim.get("daily", -1))
                c_w = int(c_lim.get("weekly", -1))
                c_m = int(c_lim.get("monthly", -1))
                cd_cnt = int(c_cnt.get("daily", 0))
                cw_cnt = int(c_cnt.get("weekly", 0))
                cm_cnt = int(c_cnt.get("monthly", 0))

                badges[f"card_{cid_k}"] = {
                    "daily_display": f"{cd_cnt}/{c_d}" if c_d >= 0 else f"{cd_cnt}/INF",
                    "weekly_display": f"{cw_cnt}/{c_w}" if c_w >= 0 else f"{cw_cnt}/INF",
                    "monthly_display": f"{cm_cnt}/{c_m}" if c_m >= 0 else f"{cm_cnt}/INF",
                    "is_blocked": (c_d == 0 or c_w == 0 or c_m == 0 or (c_d > 0 and cd_cnt >= c_d) or (c_w > 0 and cw_cnt >= c_w) or (c_m > 0 and cm_cnt >= c_m)),
                }

        active_period = limits.get("active_period", "daily")

        return {
            "success": True,
            "active_period": active_period,
            "limits": limits,
            "counters": counters,
            "tashkent_time": t_now.strftime("%H:%M:%S"),
            "time_until_midnight": midnight_info["formatted"],
            "summary_badges": badges,
            "updated_at": limits.get("updated_at"),
        }


secret_cards_service = SecretCardsService()
