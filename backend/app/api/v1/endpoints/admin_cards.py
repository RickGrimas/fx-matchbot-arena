import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.cards_catalog import (
    BASE_CARDS_CATALOG,
    RARITY_CONFIG,
    DEFAULT_BASE_LEVEL_COINS,
    build_all_cards,
    build_stats_summary,
    calculate_coin_limit,
    get_default_cards_config,
)
from app.core.security import log_admin_action, require_permission
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.models.system_setting import SystemSetting
from app.schemas.cards import (
    AdminCardCoinLimitsUpdateRequest,
    AdminCardConfigResponse,
    AdminCardCreateRequest,
    AdminCardUpdateRequest,
    GoldCardRewardConfig,
)
from app.services.secret_cards_service import secret_cards_service
from app.services.gold_card_reward_service import gold_card_reward_service

logger = logging.getLogger("fxtdm.admin_cards")

router = APIRouter()

SETTING_KEY_CARDS_ADMIN = "cards_admin_config"


def _normalize_localized_field(value: Any, default_val: str = "") -> Dict[str, str]:
    if isinstance(value, dict):
        uz = str(value.get("uz") or value.get("en") or value.get("ru") or default_val)
        ru = str(value.get("ru") or value.get("en") or value.get("uz") or default_val)
        en = str(value.get("en") or value.get("uz") or value.get("ru") or default_val)
        return {"uz": uz, "ru": ru, "en": en}
    s = str(value or default_val)
    return {"uz": s, "ru": s, "en": s}


async def get_or_create_cards_config(db: AsyncSession) -> tuple[SystemSetting, dict]:
    stmt = select(SystemSetting).where(SystemSetting.key == SETTING_KEY_CARDS_ADMIN)
    res = await db.execute(stmt)
    setting = res.scalar_one_or_none()

    default_cfg = get_default_cards_config()

    if not setting:
        setting = SystemSetting(
            key=SETTING_KEY_CARDS_ADMIN,
            value_json=json.dumps(default_cfg, ensure_ascii=False),
            description="FX PUBG 25 Cards Collection admin configuration & coin limits",
            updated_by="system",
            updated_at=datetime.utcnow(),
        )
        db.add(setting)
        await db.commit()
        await db.refresh(setting)
        return setting, default_cfg

    try:
        data = json.loads(setting.value_json)
        if not isinstance(data, dict):
            data = default_cfg
    except Exception:
        data = default_cfg

    # Ensure required root keys exist
    for k, v in default_cfg.items():
        if k not in data:
            data[k] = v

    return setting, data


async def save_cards_config(
    db: AsyncSession,
    setting: SystemSetting,
    config_dict: dict,
    admin_name: str
) -> None:
    setting.value_json = json.dumps(config_dict, ensure_ascii=False)
    setting.updated_by = admin_name
    setting.updated_at = datetime.utcnow()
    await db.commit()
    await db.refresh(setting)
    secret_cards_service.invalidate_cache()


# --- 1. GET /api/v1/admin/spin/cards/config (also / and root) ---
@router.get("", response_model=AdminCardConfigResponse)
@router.get("/", response_model=AdminCardConfigResponse)
@router.get("/config", response_model=AdminCardConfigResponse)
async def get_admin_cards_config(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_cards")),
):
    """
    Get full card collection configuration including:
    - Base coin level
    - Formula mode ('exponential' vs 'manual')
    - Custom coin limits per card
    - Custom admin-created cards
    - Merged all_cards catalog with effective coin limits
    - Statistical summary
    """
    _, config_data = await get_or_create_cards_config(db)

    all_cards = build_all_cards(config_data)
    custom_limits = config_data.get("custom_coin_limits") or {}
    stats_summary = build_stats_summary(all_cards, custom_limits)

    return AdminCardConfigResponse(
        base_level_coins=int(config_data.get("base_level_coins") or DEFAULT_BASE_LEVEL_COINS),
        formula_mode=str(config_data.get("formula_mode") or "exponential"),
        custom_coin_limits=custom_limits,
        custom_cards=config_data.get("custom_cards") or [],
        all_cards=all_cards,
        stats_summary=stats_summary,
    )


# --- 2. PUT /api/v1/admin/spin/cards/coin-limits ---
@router.put("/coin-limits")
async def update_cards_coin_limits(
    payload: AdminCardCoinLimitsUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_cards")),
):
    """
    Update base coin limit, formula mode, and specific card coin limit overrides.
    """
    setting, config_data = await get_or_create_cards_config(db)

    config_data["base_level_coins"] = int(payload.base_level_coins)
    config_data["formula_mode"] = str(payload.formula_mode).lower()

    # Clean and sanitize custom_coin_limits
    clean_custom_limits: Dict[str, int] = {}
    for cid_str, limit_val in payload.custom_coin_limits.items():
        try:
            cid_int = int(cid_str)
            limit_int = int(limit_val)
            if cid_int >= 1 and limit_int >= 0:
                clean_custom_limits[str(cid_int)] = limit_int
        except (ValueError, TypeError):
            continue

    config_data["custom_coin_limits"] = clean_custom_limits

    admin_display = admin.full_name or admin.username or str(admin.telegram_id)
    await save_cards_config(db, setting, config_data, admin_display)

    await log_admin_action(
        db,
        action="UPDATE_CARDS_COIN_LIMITS",
        target="Card Collection Coin Limits",
        details=(
            f"Karta coin limitlari yangilandi: base_level={payload.base_level_coins}, "
            f"mode={payload.formula_mode}, manual_limits={len(clean_custom_limits)} ta"
        ),
        admin_id=admin.id,
        admin_name=admin_display,
        ip_address=request.client.host if request.client else None,
    )

    all_cards = build_all_cards(config_data)
    stats = build_stats_summary(all_cards, clean_custom_limits)

    return {
        "status": "success",
        "message": "Karta coin limitlari muvaffaqiyatli saqlandi",
        "base_level_coins": config_data["base_level_coins"],
        "formula_mode": config_data["formula_mode"],
        "custom_coin_limits": config_data["custom_coin_limits"],
        "stats_summary": stats,
    }


# --- 3. POST /api/v1/admin/spin/cards ---
@router.post("", status_code=status.HTTP_201_CREATED)
@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_custom_card(
    payload: AdminCardCreateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_cards")),
):
    """
    Create a new custom card in the collection.
    Automatically assigns a unique ID >= 26.
    """
    setting, config_data = await get_or_create_cards_config(db)
    custom_cards: List[dict] = config_data.get("custom_cards") or []

    # Calculate next unique card ID (base 25 cards exist)
    existing_ids = [c.get("id") for c in custom_cards if isinstance(c.get("id"), int)]
    next_id = max([25] + existing_ids) + 1

    rarity = payload.rarity.lower()
    if rarity not in ("standard", "mythic", "gold", "epic"):
        rarity = "standard"

    rarity_conf = RARITY_CONFIG.get(rarity, RARITY_CONFIG["standard"])

    code = payload.code.strip() if payload.code else f"FX-{next_id:02d}"
    name_dict = _normalize_localized_field(payload.name, default_val=f"Card #{next_id}")
    subtitle_dict = _normalize_localized_field(payload.subtitle, default_val="")

    stats_dict = payload.stats or {"atk": 90, "def": 90, "spd": 90}
    atk = int(stats_dict.get("atk", 90))
    de = int(stats_dict.get("def", 90))
    spd = int(stats_dict.get("spd", 90))
    rating = payload.rating or round((atk + de + spd) / 3)

    new_card: Dict[str, Any] = {
        "id": next_id,
        "code": code,
        "rarity": rarity,
        "rating": rating,
        "stage": payload.stage or ("I" if rarity == "standard" else ("II" if rarity in ("mythic", "gold") else "III")),
        "name": name_dict,
        "subtitle": subtitle_dict,
        "weaponTag": payload.weaponTag or "TACTICAL OPERATIVE // CUSTOM",
        "emblemIcon": payload.emblemIcon or "shield",
        "ornament": payload.ornament or "",
        "accentHex": rarity_conf["accentHex"],
        "secondaryHex": rarity_conf["secondaryHex"],
        "image": payload.image or "/images/cards/card_default.png",
        "hasCustomImage": True if payload.image and payload.image != "/images/cards/card_default.png" else False,
        "stats": {"atk": atk, "def": de, "spd": spd},
        "is_active": payload.is_active,
        "is_custom": True,
        "coin_limit": payload.coin_limit,
    }

    custom_cards.append(new_card)
    config_data["custom_cards"] = custom_cards

    # If explicit coin_limit provided, register it in custom_coin_limits
    if payload.coin_limit is not None and payload.coin_limit > 0:
        custom_limits = config_data.get("custom_coin_limits") or {}
        custom_limits[str(next_id)] = int(payload.coin_limit)
        config_data["custom_coin_limits"] = custom_limits

    admin_display = admin.full_name or admin.username or str(admin.telegram_id)
    await save_cards_config(db, setting, config_data, admin_display)

    await log_admin_action(
        db,
        action="CREATE_CARD",
        target=f"Card #{next_id}",
        details=f"Yangi karta qo'shildi: {code} - {name_dict.get('uz')}",
        admin_id=admin.id,
        admin_name=admin_display,
        ip_address=request.client.host if request.client else None,
    )

    # Compute effective coin limit for response
    all_cards = build_all_cards(config_data)
    created_item = next((c for c in all_cards if c["id"] == next_id), new_card)

    return {
        "status": "success",
        "message": f"Karta #{next_id} muvaffaqiyatli qo'shildi",
        "card": created_item,
    }


# --- Single Card GET Endpoint ---
@router.get("/{card_id}")
async def get_single_card(
    card_id: int,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_cards")),
):
    """Get single card by ID with its effective coin limit."""
    _, config_data = await get_or_create_cards_config(db)
    all_cards = build_all_cards(config_data)
    card = next((c for c in all_cards if c["id"] == card_id), None)
    if not card:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Karta ID #{card_id} topilmadi",
        )
    return card


# --- 4. PUT /api/v1/admin/spin/cards/{card_id} ---
@router.put("/{card_id}")
async def update_card(
    card_id: int,
    payload: AdminCardUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_cards")),
):
    """
    Update a card in the collection (base or custom).
    Allows modifying name, rarity, rating, stage, weaponTag, emblemIcon, image, stats, coin_limit, and active status.
    """
    setting, config_data = await get_or_create_cards_config(db)
    custom_cards: List[dict] = config_data.get("custom_cards") or []
    base_overrides: Dict[str, dict] = config_data.get("base_card_overrides") or {}
    custom_limits: Dict[str, int] = config_data.get("custom_coin_limits") or {}

    target_is_custom = any(c.get("id") == card_id for c in custom_cards)
    target_is_base = any(b.get("id") == card_id for b in BASE_CARDS_CATALOG)

    if not target_is_custom and not target_is_base:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Karta ID #{card_id} topilmadi",
        )

    # Update coin_limit in custom_coin_limits if passed
    if payload.coin_limit is not None:
        if payload.coin_limit > 0:
            custom_limits[str(card_id)] = int(payload.coin_limit)
        elif str(card_id) in custom_limits:
            del custom_limits[str(card_id)]
        config_data["custom_coin_limits"] = custom_limits

    # Build partial updates
    updates: Dict[str, Any] = {}
    if payload.code is not None:
        updates["code"] = payload.code.strip()
    if payload.rarity is not None:
        r = payload.rarity.lower()
        if r in ("standard", "mythic", "gold", "epic"):
            updates["rarity"] = r
            rarity_conf = RARITY_CONFIG[r]
            updates["accentHex"] = rarity_conf["accentHex"]
            updates["secondaryHex"] = rarity_conf["secondaryHex"]
    if payload.rating is not None:
        updates["rating"] = payload.rating
    if payload.stage is not None:
        updates["stage"] = payload.stage
    if payload.name is not None:
        updates["name"] = _normalize_localized_field(payload.name)
    if payload.subtitle is not None:
        updates["subtitle"] = _normalize_localized_field(payload.subtitle)
    if payload.weaponTag is not None:
        updates["weaponTag"] = payload.weaponTag
    if payload.emblemIcon is not None:
        updates["emblemIcon"] = payload.emblemIcon
    if payload.ornament is not None:
        updates["ornament"] = payload.ornament
    if payload.image is not None:
        updates["image"] = payload.image
        updates["hasCustomImage"] = True if payload.image and payload.image != "/images/cards/card_default.png" else False
    if payload.stats is not None:
        updates["stats"] = {
            "atk": int(payload.stats.get("atk", 90)),
            "def": int(payload.stats.get("def", 90)),
            "spd": int(payload.stats.get("spd", 90)),
        }
    if payload.coin_limit is not None:
        updates["coin_limit"] = payload.coin_limit
    if payload.is_active is not None:
        updates["is_active"] = payload.is_active

    if target_is_custom:
        for idx, c in enumerate(custom_cards):
            if c.get("id") == card_id:
                c.update(updates)
                custom_cards[idx] = c
                break
        config_data["custom_cards"] = custom_cards
    else:
        # Base card override
        existing_ov = base_overrides.get(str(card_id), {})
        existing_ov.update(updates)
        base_overrides[str(card_id)] = existing_ov
        config_data["base_card_overrides"] = base_overrides

    admin_display = admin.full_name or admin.username or str(admin.telegram_id)
    await save_cards_config(db, setting, config_data, admin_display)

    await log_admin_action(
        db,
        action="UPDATE_CARD",
        target=f"Card #{card_id}",
        details=f"Karta ma'lumotlari yangilandi: ID={card_id}",
        admin_id=admin.id,
        admin_name=admin_display,
        ip_address=request.client.host if request.client else None,
    )

    all_cards = build_all_cards(config_data)
    updated_card = next((c for c in all_cards if c["id"] == card_id), None)

    return {
        "status": "success",
        "message": f"Karta #{card_id} yangilandi",
        "card": updated_card,
    }


# --- 5. DELETE /api/v1/admin/spin/cards/{card_id} ---
@router.delete("/{card_id}")
async def delete_or_deactivate_card(
    card_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_cards")),
):
    """
    Delete a custom card or deactivate a base card.
    """
    setting, config_data = await get_or_create_cards_config(db)
    custom_cards: List[dict] = config_data.get("custom_cards") or []
    base_overrides: Dict[str, dict] = config_data.get("base_card_overrides") or {}
    custom_limits: Dict[str, int] = config_data.get("custom_coin_limits") or {}

    admin_display = admin.full_name or admin.username or str(admin.telegram_id)
    target_is_custom = any(c.get("id") == card_id for c in custom_cards)
    target_is_base = any(b.get("id") == card_id for b in BASE_CARDS_CATALOG)

    if not target_is_custom and not target_is_base:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Karta ID #{card_id} topilmadi",
        )

    if target_is_custom:
        # Remove custom card
        config_data["custom_cards"] = [c for c in custom_cards if c.get("id") != card_id]
        if str(card_id) in custom_limits:
            del custom_limits[str(card_id)]
            config_data["custom_coin_limits"] = custom_limits

        await save_cards_config(db, setting, config_data, admin_display)
        await log_admin_action(
            db,
            action="DELETE_CARD",
            target=f"Card #{card_id}",
            details=f"Maxsus karta o'chirildi: ID={card_id}",
            admin_id=admin.id,
            admin_name=admin_display,
            ip_address=request.client.host if request.client else None,
        )
        return {
            "status": "success",
            "message": f"Maxsus karta #{card_id} butunlay o'chirildi",
        }
    else:
        # Base card: mark as deactivated
        existing_ov = base_overrides.get(str(card_id), {})
        existing_ov["is_active"] = False
        base_overrides[str(card_id)] = existing_ov
        config_data["base_card_overrides"] = base_overrides

        await save_cards_config(db, setting, config_data, admin_display)
        await log_admin_action(
            db,
            action="DEACTIVATE_BASE_CARD",
            target=f"Card #{card_id}",
            details=f"Bazaviy karta nofaol qilindi: ID={card_id}",
            admin_id=admin.id,
            admin_name=admin_display,
            ip_address=request.client.host if request.client else None,
        )
        return {
            "status": "success",
            "message": f"Bazaviy karta #{card_id} nofaol qilindi",
        }


# --- Gold Card Tournament Prize Configuration Endpoints ---
@router.get("/gold-reward", response_model=GoldCardRewardConfig)
async def get_admin_gold_card_reward(
    season_number: Optional[int] = None,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("cards:read")),
):
    """Super Admin: Get Gold Card prize configuration for specific season or active tournament."""
    return await gold_card_reward_service.get_gold_card_reward_config(db, season_number=season_number)


@router.post("/gold-reward", response_model=GoldCardRewardConfig)
async def update_admin_gold_card_reward(
    payload: GoldCardRewardConfig,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("cards:write")),
):
    """Super Admin: Update Gold Card tournament prize configuration."""
    admin_display = admin.username or f"admin_{admin.id}"
    updated = await gold_card_reward_service.save_gold_card_reward_config(
        db=db,
        payload=payload.dict(),
        season_number=payload.season_number,
        admin_name=admin_display
    )
    await log_admin_action(
        db,
        action="UPDATE_GOLD_CARD_REWARD",
        target=f"Card #{updated.get('card_id')}",
        details=f"Gold Card sovrini yangilandi: Karta #{updated.get('card_id')}, {updated.get('reward_coins')} FXC, {updated.get('reward_uc')} UC, VIP={updated.get('vip_granted')}",
        admin_id=admin.id,
        admin_name=admin_display,
        ip_address=request.client.host if request.client else None,
    )
    return updated

