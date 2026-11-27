import json
import logging
import random
from datetime import datetime
from typing import Dict, List, Optional, Any

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.system_setting import SystemSetting
from app.core.security import get_current_user, check_rate_limit, check_maintenance_mode
from app.core.cards_catalog import (
    DEFAULT_BASE_LEVEL_COINS,
    build_all_cards,
    get_default_cards_config,
)
from app.schemas.cards import (
    PlayerCardCatalogConfigResponse,
    PublicRiggedOddsResponse,
    UserVipStatusResponse,
    CardDrawResponse,
    CardPickRequest,
    CardPickResponse,
    BuyPicksRequest,
    BuyPicksResponse,
    GrandPrizeInfo,
    GoldCardRewardConfig,
)
from app.models.user import User
from app.services.secret_cards_service import secret_cards_service, KEY_CARD_DROP_COUNTERS
from app.services.gold_card_reward_service import gold_card_reward_service


logger = logging.getLogger("fxtdm.cards")

router = APIRouter()

TOTAL_CARDS_COUNT = 25
MAX_CARDS_ALLOWED = 100
SETTING_KEY_CARDS_ADMIN = "cards_admin_config"


class CardStateResponse(BaseModel):
    unlocked_card_ids: List[int] = Field(default_factory=list)
    unlocked_card_levels: Dict[str, int] = Field(default_factory=dict)
    card_stars: Dict[str, int] = Field(default_factory=dict)
    card_counts: Dict[str, int] = Field(default_factory=dict)
    card_tap_countdown: int = Field(default=1000, ge=0, le=1000)
    card_picks_available: int = Field(default=0, ge=0)
    lifetime_coins_milestone: int = Field(default=0, ge=0)
    gold_card_won: bool = Field(default=False)
    active_card_id: Optional[int] = None
    active_card_taps: int = 0
    current_level: int = 1
    consecutive_non_rare: int = 0
    is_vip: bool = Field(default=False)


class CardSyncRequest(BaseModel):
    unlocked_card_ids: List[int] = Field(default_factory=list)
    unlocked_card_levels: Dict[str, int] = Field(default_factory=dict)
    card_stars: Dict[str, int] = Field(default_factory=dict)
    card_counts: Dict[str, int] = Field(default_factory=dict)
    card_tap_countdown: Optional[int] = Field(default=1000, ge=0, le=1000)
    card_picks_available: Optional[int] = Field(default=0, ge=0)
    lifetime_coins_milestone: Optional[int] = Field(default=0, ge=0)
    gold_card_won: Optional[bool] = Field(default=False)
    consecutive_non_rare: Optional[int] = 0
    active_card_id: Optional[int] = None
    active_card_taps: int = Field(default=0, ge=0)


def _sanitize_card_state(raw: dict) -> dict:
    raw_ids = raw.get("unlocked_card_ids") or []
    unlocked_ids: List[int] = []
    seen = set()
    for cid in raw_ids:
        try:
            cid_int = int(cid)
            if 1 <= cid_int <= MAX_CARDS_ALLOWED and cid_int not in seen:
                seen.add(cid_int)
                unlocked_ids.append(cid_int)
        except (ValueError, TypeError):
            continue

    raw_levels = raw.get("unlocked_card_levels") or {}
    unlocked_levels: Dict[str, int] = {}
    if isinstance(raw_levels, dict):
        for k, v in raw_levels.items():
            try:
                cid_int = int(k)
                lvl_int = int(v)
                if 1 <= cid_int <= MAX_CARDS_ALLOWED and 1 <= lvl_int <= MAX_CARDS_ALLOWED:
                    unlocked_levels[str(cid_int)] = lvl_int
            except (ValueError, TypeError):
                continue

    # Ensure every unlocked card has a level recorded
    for idx, cid_int in enumerate(unlocked_ids):
        if str(cid_int) not in unlocked_levels:
            unlocked_levels[str(cid_int)] = idx + 1

    # Stars & Counts mapping for collection duplicates
    raw_stars = raw.get("card_stars") or {}
    card_stars: Dict[str, int] = {}
    if isinstance(raw_stars, dict):
        for k, v in raw_stars.items():
            try:
                cid_int = int(k)
                stars_int = max(1, int(v))
                if 1 <= cid_int <= MAX_CARDS_ALLOWED:
                    card_stars[str(cid_int)] = stars_int
            except (ValueError, TypeError):
                continue

    raw_counts = raw.get("card_counts") or {}
    card_counts: Dict[str, int] = {}
    if isinstance(raw_counts, dict):
        for k, v in raw_counts.items():
            try:
                cid_int = int(k)
                count_int = max(1, int(v))
                if 1 <= cid_int <= MAX_CARDS_ALLOWED:
                    card_counts[str(cid_int)] = count_int
            except (ValueError, TypeError):
                continue

    # Sync stars with unlocked cards
    for cid_int in unlocked_ids:
        s_key = str(cid_int)
        if s_key not in card_counts:
            card_counts[s_key] = 1
        if s_key not in card_stars:
            card_stars[s_key] = card_counts[s_key]

    # Countdown and Available picks
    try:
        card_tap_countdown = int(raw.get("card_tap_countdown", 1000))
        if card_tap_countdown < 0 or card_tap_countdown > 1000:
            card_tap_countdown = 1000
    except (ValueError, TypeError):
        card_tap_countdown = 1000

    try:
        card_picks_available = max(0, int(raw.get("card_picks_available", 0)))
    except (ValueError, TypeError):
        card_picks_available = 0

    try:
        lifetime_coins_milestone = max(0, int(raw.get("lifetime_coins_milestone", 0)))
    except (ValueError, TypeError):
        lifetime_coins_milestone = 0

    gold_card_won = bool(raw.get("gold_card_won", False))

    active_card_id = raw.get("active_card_id")
    if active_card_id is not None:
        try:
            active_card_id = int(active_card_id)
            if not (1 <= active_card_id <= MAX_CARDS_ALLOWED) or active_card_id in seen:
                active_card_id = None
        except (ValueError, TypeError):
            active_card_id = None

    try:
        active_card_taps = max(0, int(raw.get("active_card_taps") or 0))
    except (ValueError, TypeError):
        active_card_taps = 0

    if active_card_id is None:
        active_card_taps = 0

    try:
        consecutive_non_rare = max(0, int(raw.get("consecutive_non_rare") or 0))
    except (ValueError, TypeError):
        consecutive_non_rare = 0

    current_level = min(MAX_CARDS_ALLOWED, len(unlocked_ids) + 1)

    return {
        "unlocked_card_ids": unlocked_ids,
        "unlocked_card_levels": unlocked_levels,
        "card_stars": card_stars,
        "card_counts": card_counts,
        "card_tap_countdown": card_tap_countdown,
        "card_picks_available": card_picks_available,
        "lifetime_coins_milestone": lifetime_coins_milestone,
        "gold_card_won": gold_card_won,
        "consecutive_non_rare": consecutive_non_rare,
        "active_card_id": active_card_id,
        "active_card_taps": active_card_taps,
        "current_level": current_level,
    }


def _sync_user_coin_milestones(clean: dict, user_coins: int) -> bool:
    """
    Synchronize card picks from 1,000-coin milestones without duplicating awards
    and without ever deducting user coins. Returns True if clean state changed.
    """
    user_coins = max(0, int(user_coins or 0))
    last_milestone = max(0, int(clean.get("lifetime_coins_milestone") or 0))
    new_countdown = 1000 - (user_coins % 1000) if (user_coins % 1000) != 0 else 1000
    changed = clean.get("card_tap_countdown") != new_countdown
    clean["card_tap_countdown"] = new_countdown

    if last_milestone == 0:
        has_progress = (
            int(clean.get("card_picks_available") or 0) > 0
            or len(clean.get("unlocked_card_ids") or []) > 0
            or sum(int(v or 0) for v in (clean.get("card_counts") or {}).values()) > 0
        )
        if has_progress:
            # Player already has progress; anchor milestone without re-granting picks
            if user_coins > 0:
                clean["lifetime_coins_milestone"] = user_coins
                changed = True
        else:
            # Fresh initialization: grant initial 1 pick per 1,000 coins
            initial_picks = user_coins // 1000
            if initial_picks > 0 or user_coins > 0:
                clean["card_picks_available"] = initial_picks
                clean["lifetime_coins_milestone"] = user_coins
                changed = True
    elif user_coins < last_milestone:
        # Coins decreased (e.g. tournament/season reset or admin balance correction):
        # Re-anchor milestone to current coins so player can earn fresh milestone picks
        clean["lifetime_coins_milestone"] = user_coins
        changed = True
    else:
        earned_picks = max(0, (user_coins // 1000) - (last_milestone // 1000))
        if earned_picks > 0:
            clean["card_picks_available"] = int(clean.get("card_picks_available") or 0) + earned_picks
            clean["lifetime_coins_milestone"] = user_coins
            changed = True
        elif user_coins > last_milestone:
            clean["lifetime_coins_milestone"] = user_coins
            changed = True

    return changed


@router.get("/gold-reward", response_model=GoldCardRewardConfig)
async def get_gold_card_tournament_reward(
    season_number: Optional[int] = None,
    db: AsyncSession = Depends(get_db)
):
    """
    Public endpoint: Get current tournament Gold Card jackpot prize details.
    Displayed in Mystery Grid modal & player card collections.
    """
    return await gold_card_reward_service.get_gold_card_reward_config(db, season_number=season_number)


@router.get("/state", response_model=CardStateResponse)
@router.get("/state/{telegram_id}", response_model=CardStateResponse)
async def get_card_state(
    telegram_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get user's 25-card collection state from SystemSetting store along with VIP status.
    Protected: Users can only view their own collection state (unless admin).
    """
    target_tg_id = telegram_id or current_user.telegram_id
    if target_tg_id != current_user.telegram_id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Boshqa o'yinchi kartalar holatini ko'rish taqiqlangan"
        )

    setting_key = f"user_cards_{target_tg_id}"
    await check_maintenance_mode(db)
    try:
        vip_info = await secret_cards_service.get_user_vip_status(db, target_tg_id)
        is_vip = bool(vip_info.get("is_vip", False))

        stmt = select(SystemSetting).where(SystemSetting.key == setting_key)
        res = await db.execute(stmt)
        setting = res.scalar_one_or_none()

        raw_data = {}
        if setting and setting.value_json:
            try:
                raw_data = json.loads(setting.value_json)
                if not isinstance(raw_data, dict):
                    raw_data = {}
            except Exception:
                raw_data = {}

        clean = _sanitize_card_state(raw_data)
        clean["is_vip"] = is_vip

        # Milestone synchronization: every 1,000 coins earned grants 1 card pick WITHOUT deducting coins!
        if target_tg_id == current_user.telegram_id:
            user_obj = current_user
        else:
            stmt_user = select(User).where(User.telegram_id == target_tg_id)
            res_user = await db.execute(stmt_user)
            user_obj = res_user.scalar_one_or_none()

        if user_obj:
            needs_save = _sync_user_coin_milestones(clean, user_obj.coins or 0)

            if needs_save:
                now = datetime.utcnow()
                val_str = json.dumps(clean, ensure_ascii=False)
                if setting:
                    setting.value_json = val_str
                    setting.updated_at = now
                    db.add(setting)
                else:
                    setting = SystemSetting(
                        key=setting_key,
                        value_json=val_str,
                        description=f"FX PUBG 25 Cards collection state for telegram_id={target_tg_id}",
                        updated_by=str(target_tg_id),
                        updated_at=now
                    )
                    db.add(setting)
                await db.commit()

        return CardStateResponse(**clean)
    except Exception as e:
        logger.error(f"Error loading card state for {target_tg_id}: {e}", exc_info=True)
        return CardStateResponse()


@router.post("/reset")
@router.post("/reset/{telegram_id}")
async def reset_user_cards(
    telegram_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Reset user's cards collection to 0 (fresh start for the new 1000-coin pick system).
    Protected: Players can only reset their own cards (or admin).
    """
    target_tg_id = telegram_id or current_user.telegram_id
    if target_tg_id != current_user.telegram_id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Boshqa o'yinchi kartalarini tiklash taqiqlangan"
        )

    setting_key = f"user_cards_{target_tg_id}"
    empty_state = {
        "unlocked_card_ids": [],
        "unlocked_card_levels": {},
        "card_stars": {},
        "card_counts": {},
        "card_tap_countdown": 1000,
        "card_picks_available": 0,
        "gold_card_won": False,
        "active_card_id": None,
        "active_card_taps": 0,
        "current_level": 1,
    }
    try:
        stmt = select(SystemSetting).where(SystemSetting.key == setting_key)
        res = await db.execute(stmt)
        setting = res.scalar_one_or_none()
        now = datetime.utcnow()
        val_str = json.dumps(empty_state)
        if setting:
            setting.value_json = val_str
            setting.updated_at = now
        else:
            setting = SystemSetting(
                key=setting_key,
                value_json=val_str,
                description=f"FX PUBG 25 Cards collection state for telegram_id={target_tg_id}",
                updated_by=str(target_tg_id),
                updated_at=now
            )
            db.add(setting)
        await db.commit()
        return {"success": True, "message": "Cards collection reset to 0", **empty_state}
    except Exception as e:
        logger.error(f"Error resetting cards for {target_tg_id}: {e}", exc_info=True)
        return {"success": False, "message": str(e), **empty_state}



@router.post("/sync")
@router.post("/sync/{telegram_id}")
async def sync_card_state(
    payload: CardSyncRequest,
    telegram_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Save/update user's card collection state with strict anti-cheat.
    Prevents unauthorized injection of new cards or claiming gold card won.
    """
    target_tg_id = telegram_id or current_user.telegram_id
    if target_tg_id != current_user.telegram_id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Boshqa o'yinchi kartalar holatini sinxronlash taqiqlangan"
        )

    setting_key = f"user_cards_{target_tg_id}"
    clean = _sanitize_card_state(payload.model_dump())

    try:
        vip_info = await secret_cards_service.get_user_vip_status(db, target_tg_id)
        is_vip = bool(vip_info.get("is_vip", False))

        # 1. Load authoritative current server state
        stmt = select(SystemSetting).where(SystemSetting.key == setting_key).with_for_update()
        res = await db.execute(stmt)
        setting = res.scalar_one_or_none()

        current_server_state = {}
        if setting and setting.value_json:
            try:
                current_server_state = json.loads(setting.value_json)
                if not isinstance(current_server_state, dict):
                    current_server_state = {}
            except Exception:
                current_server_state = {}

        # 2. Strict Authoritative Server Progression Check:
        # Never allow client sync payload to overwrite server picks, milestones, unlocked cards, stars, or gold jackpot status.
        server_clean = _sanitize_card_state(current_server_state)
        clean["unlocked_card_ids"] = server_clean["unlocked_card_ids"]
        clean["unlocked_card_levels"] = server_clean["unlocked_card_levels"]
        clean["card_stars"] = server_clean["card_stars"]
        clean["card_counts"] = server_clean["card_counts"]
        clean["card_picks_available"] = server_clean["card_picks_available"]
        clean["lifetime_coins_milestone"] = server_clean["lifetime_coins_milestone"]
        clean["card_tap_countdown"] = server_clean["card_tap_countdown"]
        clean["gold_card_won"] = server_clean["gold_card_won"]
        clean["consecutive_non_rare"] = server_clean["consecutive_non_rare"]
        clean["current_level"] = min(MAX_CARDS_ALLOWED, len(clean["unlocked_card_ids"]) + 1)

        if target_tg_id == current_user.telegram_id:
            _sync_user_coin_milestones(clean, current_user.coins or 0)

        value_str = json.dumps(clean)
        now = datetime.utcnow()

        if setting:
            setting.value_json = value_str
            setting.updated_by = str(target_tg_id)
            setting.updated_at = now
        else:
            setting = SystemSetting(
                key=setting_key,
                value_json=value_str,
                description=f"FX PUBG 25 Cards collection state for telegram_id={target_tg_id}",
                updated_by=str(target_tg_id),
                updated_at=now
            )
            db.add(setting)

        await db.commit()
        return {
            "success": True,
            "is_vip": is_vip,
            **clean
        }
    except Exception as e:
        logger.error(f"Error syncing card state for {target_tg_id}: {e}", exc_info=True)
        return {
            "success": False,
            **clean
        }


@router.get("/catalog-config", response_model=PlayerCardCatalogConfigResponse)
async def get_cards_catalog_config(
    db: AsyncSession = Depends(get_db)
):
    """
    Get dynamic cards catalog configuration (base level coins, formula mode, custom coin limits, custom cards).
    Accessible by players to dynamically synchronize card costs and unlock limits.
    """
    try:
        # Check primary key 'cards_admin_config'
        stmt = select(SystemSetting).where(SystemSetting.key == SETTING_KEY_CARDS_ADMIN)
        res = await db.execute(stmt)
        setting = res.scalar_one_or_none()

        if not setting:
            # Fallback to legacy key if exists
            stmt_legacy = select(SystemSetting).where(SystemSetting.key == "fx_admin_cards_config")
            res_legacy = await db.execute(stmt_legacy)
            setting = res_legacy.scalar_one_or_none()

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

        all_cards = build_all_cards(config_data)
        base_level_coins = int(config_data.get("base_level_coins") or DEFAULT_BASE_LEVEL_COINS)
        formula_mode = str(config_data.get("formula_mode") or "exponential")
        custom_coin_limits = config_data.get("custom_coin_limits") or {}
        custom_cards = config_data.get("custom_cards") or []

        return PlayerCardCatalogConfigResponse(
            base_level_coins=base_level_coins,
            formula_mode=formula_mode,
            custom_coin_limits=custom_coin_limits,
            custom_cards=custom_cards,
            total_cards=len(all_cards),
            all_cards=all_cards
        )
    except Exception as e:
        logger.error(f"Error fetching cards catalog config: {e}", exc_info=True)
        default_cfg = get_default_cards_config()
        all_cards = build_all_cards(default_cfg)
        return PlayerCardCatalogConfigResponse(
            base_level_coins=DEFAULT_BASE_LEVEL_COINS,
            formula_mode="exponential",
            custom_coin_limits={},
            custom_cards=[],
            total_cards=len(all_cards),
            all_cards=all_cards
        )


# --- Rigged Odds & Authoritative Random Draw ---
@router.get("/rigged-odds", response_model=PublicRiggedOddsResponse)
async def get_public_rigged_odds(
    db: AsyncSession = Depends(get_db)
):
    """
    Public/Player view of sanitized odds distribution.
    Reflects the authoritative 4-tier matrix ('high', 'medium', 'low', 'zero').
    Cards marked with 'zero' tier are strictly 0% drop probability.
    """
    sanitized = await secret_cards_service.get_sanitized_rigged_odds(db)
    return PublicRiggedOddsResponse(**sanitized)


@router.post("/draw-random", response_model=CardDrawResponse)
@router.post("/draw-random/{telegram_id}", response_model=CardDrawResponse)
async def draw_random_card(
    telegram_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    _rate_limit: bool = Depends(check_rate_limit(max_requests=20, window_seconds=60))
):
    """
    Server-side authoritative random card draw (Roulette):
    1. Checks if player has an active Targeted Drop rig (`force_card_id`). If set,
       instantly awards that card and consumes the one-time rig.
    2. Otherwise eliminates all 'zero' tier cards (0% probability).
    3. Excludes already unlocked cards.
    4. Applies True RNG weighted selection based on active weights ('high': 100, 'medium': 20, 'low': 2).
    5. Saves chosen card as `active_card_id` in user collection state.
    """
    target_tg_id = telegram_id or current_user.telegram_id
    if target_tg_id != current_user.telegram_id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Boshqa o'yinchi nomidan ruletka aylantirish taqiqlangan"
        )
    res = await secret_cards_service.draw_authoritative_random_card(db, target_tg_id)
    return CardDrawResponse(**res)


@router.get("/vip-status", response_model=UserVipStatusResponse)
@router.get("/vip-status/{telegram_id}", response_model=UserVipStatusResponse)
async def get_user_vip_status(
    telegram_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Authoritative player VIP status check.
    Reads from SystemSetting `user_vip_{telegram_id}` and `users` table.
    """
    target_tg_id = telegram_id or current_user.telegram_id
    status_data = await secret_cards_service.get_user_vip_status(db, target_tg_id)
    return UserVipStatusResponse(**status_data)


@router.post("/pick", response_model=CardPickResponse)
@router.post("/pick/{telegram_id}", response_model=CardPickResponse)
async def pick_mystery_card(
    payload: CardPickRequest,
    telegram_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    _rate_limit: bool = Depends(check_rate_limit(max_requests=30, window_seconds=60))
):
    """
    Interactive 25-Card Mystery Grid Pick:
    1. Loads player state from SystemSetting `user_cards_{telegram_id}`.
    2. Decrements `card_picks_available` by 1.
    3. Generates randomized 25-card layout.
    4. Evaluates targeted rig if configured (ensures target card is placed in chosen slot).
    5. Unlocks the picked card or increments duplicate rating stars (1 star per copy).
    6. If Card #20 (GOLD) is picked:
       - Awards 50,000 FX Coins grand jackpot and grants VIP status!
       - Sets `gold_card_won = True`.
    7. Returns picked card info, star rating, full 25-card slot revelation array, and grand prize info.
    """
    target_tg_id = telegram_id or current_user.telegram_id
    if target_tg_id != current_user.telegram_id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Boshqa o'yinchi nomidan karta ochish taqiqlangan"
        )
    setting_key = f"user_cards_{target_tg_id}"
    await check_maintenance_mode(db)
    try:
        # 1. Fetch current cards catalog
        catalog = await secret_cards_service.get_all_cards_catalog(db)
        if not catalog:
            catalog = build_all_cards(get_default_cards_config())
        
        # Take base 25 cards
        deck = [dict(c) for c in catalog[:TOTAL_CARDS_COUNT]]
        catalog_map = {c["id"]: c for c in deck}

        # 2. Batch-fetch user cards state and drop counters with row lock (prevents race conditions)
        stmt = (
            select(SystemSetting)
            .where(SystemSetting.key.in_([setting_key, KEY_CARD_DROP_COUNTERS]))
            .with_for_update()
        )
        res = await db.execute(stmt)
        fetched_settings = {row.key: row for row in res.scalars().all()}
        setting = fetched_settings.get(setting_key)
        counters_setting = fetched_settings.get(KEY_CARD_DROP_COUNTERS)

        raw_state = {}
        if setting and setting.value_json:
            try:
                raw_state = json.loads(setting.value_json)
                if not isinstance(raw_state, dict):
                    raw_state = {}
            except Exception:
                raw_state = {}

        clean = _sanitize_card_state(raw_state)

        # 3. Milestone sync and available picks check (ZERO coin deduction!)
        # Coins represent player's permanent leaderboard/profile score and are NEVER deducted for cards.
        # Every 1,000 coins collected awards 1 card pick milestone!
        if target_tg_id == current_user.telegram_id:
            stmt_user = select(User).where(User.id == current_user.id).with_for_update()
            res_user = await db.execute(stmt_user)
            user_obj = res_user.scalar_one_or_none() or current_user
        else:
            stmt_user = select(User).where(User.telegram_id == target_tg_id).with_for_update()
            res_user = await db.execute(stmt_user)
            user_obj = res_user.scalar_one_or_none()

        if user_obj:
            _sync_user_coin_milestones(clean, user_obj.coins or 0)

        current_picks = clean.get("card_picks_available", 0)
        coins_deducted = 0

        if current_picks > 0:
            clean["card_picks_available"] = current_picks - 1
        else:
            user_balance = user_obj.coins if user_obj else 0
            countdown = clean.get("card_tap_countdown", 1000)
            return CardPickResponse(
                success=False,
                slot_index=payload.slot_index,
                card_picks_available=0,
                coins_deducted=0,
                user_coins=user_balance,
                unlocked_card_ids=clean.get("unlocked_card_ids", []),
                card_stars=clean.get("card_stars", {}),
                card_counts=clean.get("card_counts", {}),
                message=f"Karta ochish uchun tayyor tanlash imkoni kerak! Sizda hozir 0 ta imkoniyat bor. Har 1,000 coin to'plaganingizda yangi imkoniyat beriladi (keyingisiga {countdown} coin qoldi)."
            )

        # 4. Check targeted drop rig
        targeted_entry = await secret_cards_service.get_user_targeted_drop(db, target_tg_id)
        targeted_id = None
        if targeted_entry and targeted_entry.get("force_card_id"):
            try:
                forced_val = int(targeted_entry["force_card_id"])
                if forced_val in catalog_map:
                    targeted_id = forced_val
                    # Consume targeted rig
                    await secret_cards_service.set_user_targeted_drop(
                        db, target_tg_id, force_card_id=None, admin_name="mystery_grid_pick"
                    )
            except (ValueError, TypeError):
                targeted_id = None

        chosen_slot = max(0, min(24, payload.slot_index))
        pity_triggered = None
        counters, _ = secret_cards_service.parse_or_reset_drop_counters(counters_setting)

        # 5. Determine the Winning Card using Authoritative 4-Tier Odds Matrix + Limits + Pity
        if targeted_id is not None:
            chosen_card_raw = catalog_map[targeted_id]
        else:
            # Load 4-Tier Odds Matrix from Secret Room (high: 100, medium: 20, low: 2, zero: 0)
            matrix = await secret_cards_service.get_rigged_odds_matrix(db)
            card_odds = {str(item["card_id"]): item["drop_tier"] for item in matrix["cards"]}
            tier_weights = matrix.get("tier_weights") or {
                "high": 100.0,
                "medium": 20.0,
                "low": 2.0,
                "zero": 0.0,
            }

            # Load Drop Limits from 60s in-memory cache (0 DB queries)
            limits = await secret_cards_service.get_card_drop_limits_config(db)

            # Evaluate Pity Protection
            consecutive_non_rare = clean.get("consecutive_non_rare", 0)
            pity_cfg = limits.get("pity_config") or {}
            soft_pity_thresh = pity_cfg.get("soft_pity_threshold", 10)
            hard_pity_thresh = pity_cfg.get("hard_pity_threshold", 25)
            pity_enabled = pity_cfg.get("enabled", True)

            is_soft_pity = pity_enabled and (consecutive_non_rare >= soft_pity_thresh)
            is_hard_pity = pity_enabled and (consecutive_non_rare >= hard_pity_thresh)

            candidate_pool = []
            weights = []

            for c in deck:
                cid = c["id"]
                cid_str = str(cid)
                r_key = str(c.get("rarity", "standard")).lower().strip()
                tier = card_odds.get(cid_str, "medium")

                # If tier is zero -> strictly excluded (0% drop)
                if tier == "zero":
                    continue

                # Check multi-tier drop limits (daily/weekly/monthly)
                is_eligible, _ = secret_cards_service.check_card_eligibility(cid, r_key, limits, counters)
                if not is_eligible:
                    continue

                # Soft pity: if triggered, guarantee an Epic, Mythic, or Gold card if any are eligible
                if is_soft_pity and r_key not in ("epic", "mythic", "gold"):
                    continue

                w = float(tier_weights.get(tier, 20.0))
                if w <= 0:
                    continue

                # Hard pity: 5x boost to Mythic and Gold weights
                if is_hard_pity and r_key in ("mythic", "gold"):
                    w *= 5.0

                candidate_pool.append(c)
                weights.append(w)

            # Fallback if no cards match (e.g. all rare cards hit daily limit during soft pity)
            if not candidate_pool:
                candidate_pool = [c for c in deck if card_odds.get(str(c["id"])) != "zero"]
                if not candidate_pool:
                    candidate_pool = list(deck)
                weights = [float(tier_weights.get(card_odds.get(str(c["id"]), "medium"), 20.0)) or 1.0 for c in candidate_pool]
            else:
                if is_hard_pity:
                    pity_triggered = "hard_pity"
                elif is_soft_pity:
                    pity_triggered = "soft_pity"

            # Authoritative Weighted Random Selection
            chosen_card_raw = random.choices(candidate_pool, weights=weights, k=1)[0]

        chosen_cid = chosen_card_raw["id"]
        chosen_cid_str = str(chosen_cid)
        chosen_rarity = str(chosen_card_raw.get("rarity", "standard")).lower().strip()

        # Record drop in Multi-Tier Live Counters (deferred commit, zero extra SELECTs)!
        await secret_cards_service.record_card_drop(
            db,
            chosen_cid,
            chosen_rarity,
            auto_commit=False,
            counters_setting=counters_setting,
            counters_data=counters,
            counters_setting_provided=True,
        )

        # Update Pity counter
        if chosen_rarity in ("epic", "mythic", "gold"):
            clean["consecutive_non_rare"] = 0
        else:
            clean["consecutive_non_rare"] = clean.get("consecutive_non_rare", 0) + 1

        # 6. Organize 25 grid slots: place winning card at chosen_slot, shuffle the other 24!
        other_cards = [c for c in deck if c["id"] != chosen_cid]
        random.shuffle(other_cards)

        grid_cards = [None] * TOTAL_CARDS_COUNT
        grid_cards[chosen_slot] = chosen_card_raw
        other_idx = 0
        for i in range(TOTAL_CARDS_COUNT):
            if i != chosen_slot:
                grid_cards[i] = other_cards[other_idx]
                other_idx += 1

        all_slots: List[Dict[str, Any]] = []
        for idx, card_item in enumerate(grid_cards):
            cid = card_item["id"]
            all_slots.append({
                "slot_index": idx,
                "id": cid,
                "code": card_item.get("code", f"FX-{cid:02d}"),
                "rarity": card_item.get("rarity", "standard"),
                "name": card_item.get("name"),
                "subtitle": card_item.get("subtitle"),
                "weaponTag": card_item.get("weaponTag", ""),
                "image": card_item.get("image", f"/images/cards/card_{cid:02d}.png"),
                "stats": card_item.get("stats", {"atk": 95, "def": 90, "spd": 90}),
            })

        # 7. Update user collection state
        is_duplicate = chosen_cid in clean["unlocked_card_ids"]
        if chosen_cid not in clean["unlocked_card_ids"]:
            clean["unlocked_card_ids"].append(chosen_cid)
            clean["current_level"] = min(MAX_CARDS_ALLOWED, len(clean["unlocked_card_ids"]) + 1)

        old_count = clean["card_counts"].get(chosen_cid_str, 0)
        new_count = old_count + 1
        clean["card_counts"][chosen_cid_str] = new_count
        clean["card_stars"][chosen_cid_str] = new_count

        # 7.1. Check Duplicate Cashback (if card already had 5+ stars)
        cashback_coins = 0
        if is_duplicate and old_count >= 5:
            cashback_coins = 500
            if user_obj:
                user_obj.coins = (user_obj.coins or 0) + cashback_coins
                user_obj.lifetime_coins = (user_obj.lifetime_coins or 0) + cashback_coins
                db.add(user_obj)

        # 8. Check if Gold Card Jackpot was hit!
        gold_cfg = await gold_card_reward_service.get_gold_card_reward_config(db)
        gold_target_cid = int(gold_cfg.get("card_id", 20))
        is_gold = (chosen_cid == gold_target_cid or chosen_card_raw.get("rarity") == "gold")
        grand_prize = None

        if is_gold:
            clean["gold_card_won"] = True

            # Grant VIP status if configured
            if gold_cfg.get("vip_granted", True):
                try:
                    await secret_cards_service.set_user_vip_status(
                        db, target_tg_id, True, admin_name="gold_jackpot_engine", reason=f"Gold Card #{gold_target_cid} Jackpot Winner"
                    )
                except Exception as e:
                    logger.error(f"Error granting VIP to gold winner {target_tg_id}: {e}")

            # Reward coins
            reward_coins = int(gold_cfg.get("reward_coins", 50000))
            if user_obj and reward_coins > 0:
                user_obj.coins = (user_obj.coins or 0) + reward_coins
                user_obj.lifetime_coins = (user_obj.lifetime_coins or 0) + reward_coins
                db.add(user_obj)

            # Reward UC vouchers if configured
            reward_uc = int(gold_cfg.get("reward_uc", 0))
            if user_obj and reward_uc > 0:
                try:
                    from app.models.user_spin_inventory import UserSpinInventory
                    uc_inv = UserSpinInventory(
                        user_id=user_obj.id,
                        reward_type="uc",
                        title=f"{reward_uc} UC Vaucher (Gold Jackpot)",
                        amount=reward_uc,
                        description=f"Musobaqa Gold Kartasi (#{gold_target_cid}) jackpot yutug'i",
                        icon_key="diamond",
                        status="pending"
                    )
                    db.add(uc_inv)
                except Exception as e:
                    logger.error(f"Error creating UC inventory entry for gold winner: {e}")

            grand_prize = GrandPrizeInfo(
                reward_type="gold_card_jackpot",
                reward_coins=reward_coins,
                vip_granted=bool(gold_cfg.get("vip_granted", True)),
                title=str(gold_cfg.get("title") or "OLTIN GOLD KARTA JACKPOT!"),
                description=str(gold_cfg.get("description") or f"Tabriklaymiz! Siz asosiy Gold Kartani ochdingiz va {gold_cfg.get('extra_note', 'maxsus sovrin')}ni qo'lga kiritdingiz!")
            )

        # 9. Persist clean updated state to SystemSetting
        value_str = json.dumps(clean, ensure_ascii=False)
        now = datetime.utcnow()

        if setting:
            setting.value_json = value_str
            setting.updated_by = str(target_tg_id)
            setting.updated_at = now
        else:
            setting = SystemSetting(
                key=setting_key,
                value_json=value_str,
                description=f"FX PUBG 25 Cards collection state for telegram_id={target_tg_id}",
                updated_by=str(target_tg_id),
                updated_at=now
            )
            db.add(setting)

        await db.commit()

        picked_card_response = {
            **chosen_card_raw,
            "stars": new_count,
            "count": new_count,
            "is_new": (old_count == 0),
        }

        success_msg = f"Karta muvaffaqiyatli tanlandi! ({new_count}-yulduz)"
        if cashback_coins > 0:
            success_msg += f" [★5 Dublikat uchun +{cashback_coins} FXC Cashback!]"
        if pity_triggered:
            success_msg += f" [{pity_triggered.upper()} kafolati faollashdi!]"

        if coins_deducted > 0:
            success_msg += f" (-{coins_deducted} FXC sarflandi)"

        user_remaining_coins = user_obj.coins if user_obj else None

        return CardPickResponse(
            success=True,
            slot_index=chosen_slot,
            picked_card=picked_card_response,
            all_slots=all_slots,
            is_gold_jackpot=is_gold,
            grand_prize=grand_prize,
            card_tap_countdown=clean.get("card_tap_countdown", 1000),
            card_picks_available=clean.get("card_picks_available", 0),
            coins_deducted=coins_deducted,
            user_coins=user_remaining_coins,
            unlocked_card_ids=clean.get("unlocked_card_ids", []),
            card_stars=clean.get("card_stars", {}),
            card_counts=clean.get("card_counts", {}),
            gold_card_won=clean.get("gold_card_won", False),
            is_duplicate=is_duplicate,
            cashback_coins=cashback_coins,
            pity_triggered=pity_triggered,
            message=success_msg
        )

    except Exception as e:
        logger.error(f"Error picking card for {target_tg_id}: {e}", exc_info=True)
        return CardPickResponse(
            success=False,
            slot_index=payload.slot_index,
            message=f"Xatolik yuz berdi: {str(e)}"
        )


@router.post("/buy-picks", response_model=BuyPicksResponse)
@router.post("/buy-picks/{telegram_id}", response_model=BuyPicksResponse)
async def buy_card_picks_with_coins(
    payload: BuyPicksRequest,
    telegram_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    _rate_limit: bool = Depends(check_rate_limit(max_requests=30, window_seconds=60))
):
    """
    Allows a player to convert their earned coins into Card Picks directly.
    Cost: 1,000 FX Coins per 1 Pick.
    """
    target_tg_id = telegram_id or current_user.telegram_id
    if target_tg_id != current_user.telegram_id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Boshqa o'yinchi nomidan harid qilish taqiqlangan"
        )
    await check_maintenance_mode(db)

    count = max(1, min(100, payload.picks_count))
    required_coins = count * 1000

    stmt_user = select(User).where(User.telegram_id == target_tg_id).with_for_update()
    res_user = await db.execute(stmt_user)
    user_obj = res_user.scalar_one_or_none()
    if not user_obj:
        raise HTTPException(status_code=404, detail="Foydalanuvchi topilmadi")

    # Milestone synchronization: coins are NEVER deducted from the player!
    setting_key = f"user_cards_{target_tg_id}"
    stmt_setting = select(SystemSetting).where(SystemSetting.key == setting_key).with_for_update()
    res_setting = await db.execute(stmt_setting)
    setting = res_setting.scalar_one_or_none()

    raw_state = {}
    if setting and setting.value_json:
        try:
            raw_state = json.loads(setting.value_json)
            if not isinstance(raw_state, dict):
                raw_state = {}
        except Exception:
            raw_state = {}

    clean = _sanitize_card_state(raw_state)
    user_coins = max(0, user_obj.coins or 0)
    last_milestone = int(clean.get("lifetime_coins_milestone") or 0)
    earned_picks = max(0, (user_coins // 1000) - (last_milestone // 1000))

    if earned_picks > 0:
        clean["card_picks_available"] = clean.get("card_picks_available", 0) + earned_picks
        clean["lifetime_coins_milestone"] = user_coins
        picks_added = earned_picks
        msg = f"{earned_picks} ta karta ochish imkoniyati hisobingizga qo'shildi! (Coinlaringiz saqlanib qoldi)"
    else:
        picks_added = 0
        countdown = 1000 - (user_coins % 1000) if (user_coins % 1000) != 0 else 1000
        msg = f"Yangi imkoniyat olish uchun yana {countdown} coin to'plashingiz kerak. Har 1,000 coin uchun 1 ta imkoniyat beriladi (coinlar sarflanmaydi)!"

    clean["card_tap_countdown"] = 1000 - (user_coins % 1000) if (user_coins % 1000) != 0 else 1000
    new_picks = clean.get("card_picks_available", 0)

    now = datetime.utcnow()
    value_str = json.dumps(clean, ensure_ascii=False)
    if setting:
        setting.value_json = value_str
        setting.updated_by = str(target_tg_id)
        setting.updated_at = now
    else:
        setting = SystemSetting(
            key=setting_key,
            value_json=value_str,
            description=f"FX PUBG 25 Cards collection state for telegram_id={target_tg_id}",
            updated_by=str(target_tg_id),
            updated_at=now
        )
        db.add(setting)

    await db.commit()

    return BuyPicksResponse(
        success=True,
        picks_added=picks_added,
        card_picks_available=new_picks,
        coins_deducted=0,
        remaining_coins=user_obj.coins or 0,
        message=msg
    )



