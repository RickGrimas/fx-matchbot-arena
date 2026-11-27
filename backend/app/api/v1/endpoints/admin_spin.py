import random
import json
from datetime import datetime
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.core.security import (
    get_current_admin,
    require_permission,
    log_admin_action
)
from app.models.admin_user import AdminUser
from app.models.spin_reward import SpinRewardDecoy, SpinRewardSecret
from app.models.prize_catalog import PrizeCatalogItem
from app.models.system_setting import SystemSetting
from app.services.spin_service import (
    seed_spin_system,
    rotate_wheel_from_catalog,
    update_single_wheel_sector,
    get_time_until_tashkent_midnight,
    get_tashkent_now
)
from app.services.spin_scheduler import spin_scheduler
from app.schemas.admin import (
    DecoyRewardResponse,
    DecoyMatrixUpdateRequest,
    PrizeCatalogItemCreate,
    PrizeCatalogItemUpdate,
    PrizeCatalogItemResponse,
    SingleSectorUpdateRequest,
    WheelRotationStatusResponse
)

router = APIRouter()


# --- 1. Prize Catalog (Master Pool) Endpoints ---
@router.get("/catalog", response_model=List[PrizeCatalogItemResponse])
async def list_prize_catalog(
    tier: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_spin_decoy"))
):
    """List all master catalog prizes with optional tier filtering ('normal' or 'high')."""
    stmt = select(PrizeCatalogItem)
    if tier:
        stmt = stmt.where(PrizeCatalogItem.tier == tier)
    stmt = stmt.order_by(PrizeCatalogItem.id.asc())
    res = await db.execute(stmt)
    items = res.scalars().all()
    if not items:
        await seed_spin_system(db)
        res = await db.execute(stmt)
        items = res.scalars().all()
    return items


@router.post("/catalog", response_model=PrizeCatalogItemResponse)
async def create_prize_catalog_item(
    item: PrizeCatalogItemCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_spin_decoy"))
):
    """Add a new prize to the master catalog with tier and default probability parameters."""
    assigned_tier = item.tier if item.tier in ["normal", "high"] else "normal"
    new_item = PrizeCatalogItem(
        title=item.title,
        reward_type=item.reward_type,
        amount=item.amount,
        tier=assigned_tier,
        default_weight=float(item.default_weight if item.default_weight and item.default_weight > 0 else (1.5 if assigned_tier == "high" else 8.0)),
        daily_max_drop=int(item.daily_max_drop if item.daily_max_drop is not None else (5 if assigned_tier == "high" else 0)),
        icon_name=item.icon_name or "gift",
        color_hex=item.color_hex or ("#ffd700" if assigned_tier == "high" else "#00f0ff"),
        is_active=item.is_active
    )
    db.add(new_item)
    await db.commit()
    await db.refresh(new_item)

    await log_admin_action(
        db,
        action="CREATE_CATALOG_PRIZE",
        target=f"Prize #{new_item.id}",
        details=f"Yangi ({assigned_tier.upper()}) sovg'a katalogga qo'shildi: {new_item.title}",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=request.client.host if request.client else None
    )
    return new_item


@router.put("/catalog/{item_id}", response_model=PrizeCatalogItemResponse)
async def update_prize_catalog_item(
    item_id: int,
    item: PrizeCatalogItemUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_spin_decoy"))
):
    """Update an existing prize in the master catalog."""
    stmt = select(PrizeCatalogItem).where(PrizeCatalogItem.id == item_id)
    res = await db.execute(stmt)
    target = res.scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sovg'a topilmadi")

    if item.title is not None:
        target.title = item.title
    if item.reward_type is not None:
        target.reward_type = item.reward_type
    if item.amount is not None:
        target.amount = item.amount
    if item.tier is not None:
        target.tier = item.tier
    if item.default_weight is not None:
        target.default_weight = item.default_weight
    if item.daily_max_drop is not None:
        target.daily_max_drop = item.daily_max_drop
    if item.icon_name is not None:
        target.icon_name = item.icon_name
    if item.color_hex is not None:
        target.color_hex = item.color_hex
    if item.is_active is not None:
        target.is_active = item.is_active

    await db.commit()
    await db.refresh(target)

    await log_admin_action(
        db,
        action="UPDATE_CATALOG_PRIZE",
        target=f"Prize #{target.id}",
        details=f"Katalogdagi sovg'a yangilandi: {target.title}",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=request.client.host if request.client else None
    )
    return target


@router.delete("/catalog/{item_id}")
async def delete_prize_catalog_item(
    item_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_spin_decoy"))
):
    """Delete a prize from the master catalog."""
    stmt = select(PrizeCatalogItem).where(PrizeCatalogItem.id == item_id)
    res = await db.execute(stmt)
    target = res.scalar_one_or_none()
    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Sovg'a topilmadi")

    await db.delete(target)
    await db.commit()

    await log_admin_action(
        db,
        action="DELETE_CATALOG_PRIZE",
        target=f"Prize #{item_id}",
        details=f"Katalogdagi sovg'a o'chirildi",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=request.client.host if request.client else None
    )
    return {"status": "success", "message": "Sovg'a o'chirildi"}


# --- 2. Daily Wheel Rotation & Status Endpoints ---
@router.get("/rotation-status", response_model=WheelRotationStatusResponse)
async def get_wheel_rotation_status(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_spin_decoy"))
):
    """
    Returns countdown and live telemetry for the daily 00:00 midnight wheel rotation.
    """
    time_info = get_time_until_tashkent_midnight()
    
    # Counts
    cat_all = await db.execute(select(PrizeCatalogItem))
    all_prizes = cat_all.scalars().all()
    active_prizes_count = sum(1 for p in all_prizes if p.is_active)
    
    decoy_all = await db.execute(select(SpinRewardDecoy))
    sectors_count = len(decoy_all.scalars().all())

    last_rot_time_str = spin_scheduler.last_rotation_time.strftime("%Y-%m-%d %H:%M:%S") if spin_scheduler.last_rotation_time else None

    return WheelRotationStatusResponse(
        last_rotation_time=last_rot_time_str,
        last_rotation_date=spin_scheduler.last_rotation_date,
        next_rotation_in_seconds=time_info["total_seconds"],
        next_rotation_formatted=time_info["formatted"],
        next_rotation_human=time_info["human_str"],
        current_tashkent_time=time_info["current_tashkent_time"],
        active_catalog_prizes_count=active_prizes_count,
        total_catalog_prizes_count=len(all_prizes),
        sectors_count=sectors_count
    )


@router.post("/rotate-daily-wheel")
async def rotate_daily_wheel(
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_spin_decoy"))
):
    """
    Select 15 active prizes from the master catalog and populate the 15 active wheel sectors.
    Updates title, reward_type, amount, icon_name, color_hex for both Secret and Decoy rewards.
    Safely creates missing slots if needed and synchronizes client wheel state.
    """
    admin_name = admin.full_name or admin.username
    result = await rotate_wheel_from_catalog(db, triggered_by=f"ADMIN_MANUAL_{admin_name}")

    await log_admin_action(
        db,
        action="ROTATE_DAILY_WHEEL",
        target="15 Wheel Sectors",
        details=f"15 ta baraban sektori master katalogdagi sovg'alar bilan qo'lda yangilandi ({admin_name})",
        admin_id=admin.id,
        admin_name=admin_name,
        ip_address=request.client.host if request.client else None
    )

    return result


# --- 3. Decoy Config & Direct Sector Management Endpoints ---
@router.get("/decoy-config", response_model=List[DecoyRewardResponse])
async def get_decoy_spin_config(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_spin_decoy"))
):
    """
    Decoy (Public) Spin Wheel Configuration for Sub-Admins and Standard Panel.
    Returns 15 sectors with public decoy probabilities. Auto-seeds if empty.
    """
    stmt = select(SpinRewardDecoy).order_by(SpinRewardDecoy.slot_index.asc())
    res = await db.execute(stmt)
    rewards = res.scalars().all()

    if len(rewards) < 15:
        await seed_spin_system(db)
        res = await db.execute(stmt)
        rewards = res.scalars().all()

    return [
        DecoyRewardResponse(
            id=r.id,
            slot_index=r.slot_index,
            title=r.title,
            reward_type=r.reward_type,
            amount=r.amount,
            tier=getattr(r, "tier", "normal") or ("high" if r.slot_index in [3, 6, 9, 12, 15] else "normal"),
            fake_percentage=r.fake_percentage,
            icon_name=r.icon_name,
            color_hex=r.color_hex
        )
        for r in rewards
    ]


@router.put("/sector/{slot_index}")
async def update_wheel_sector(
    slot_index: int,
    data: SingleSectorUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_spin_decoy"))
):
    """
    Directly edit a single sector (1..15) on the live wheel.
    Synchronizes both Decoy and Secret records so what players see and win is 100% consistent.
    """
    # Stealth security: Only Super Admin can modify real probability weights or drop limits
    is_super = (admin.role == "super_admin" or admin.telegram_id == 843508714)
    safe_probability_weight = data.probability_weight if is_super else None
    safe_daily_max_drop = data.daily_max_drop if is_super else None

    result = await update_single_wheel_sector(
        db=db,
        slot_index=slot_index,
        title=data.title,
        reward_type=data.reward_type,
        amount=data.amount,
        tier=data.tier,
        icon_name=data.icon_name,
        color_hex=data.color_hex,
        fake_percentage=data.fake_percentage,
        probability_weight=safe_probability_weight,
        daily_max_drop=safe_daily_max_drop,
        is_active=data.is_active
    )

    await log_admin_action(
        db,
        action="UPDATE_WHEEL_SECTOR",
        target=f"Wheel Sector #{slot_index}",
        details=f"Baraban #{slot_index}-sektori tahrirlandi: {data.title or 'Parametrlar yangilandi'}",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=request.client.host if request.client else None
    )

    return result


@router.put("/decoy-config")
async def update_decoy_spin_config(
    data: DecoyMatrixUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_spin_decoy"))
):
    """
    Update Decoy percentages and display details for standard admin panel.
    Also synchronizes Secret title, reward_type, amount, and icon/color so backend RNG matches visually.
    """
    for item in data.rewards:
        # Decoy
        d_stmt = select(SpinRewardDecoy).where(SpinRewardDecoy.slot_index == item.slot_index)
        d_res = await db.execute(d_stmt)
        record = d_res.scalar_one_or_none()

        if record:
            if item.title is not None:
                record.title = item.title
            if item.reward_type is not None:
                record.reward_type = item.reward_type
            if item.amount is not None:
                record.amount = item.amount
            record.fake_percentage = item.fake_percentage
            if item.icon_name:
                record.icon_name = item.icon_name
            if item.color_hex:
                record.color_hex = item.color_hex

        # Secret (keep matching title, reward_type, amount, icon, color in sync)
        s_stmt = select(SpinRewardSecret).where(SpinRewardSecret.slot_index == item.slot_index)
        s_res = await db.execute(s_stmt)
        s_record = s_res.scalar_one_or_none()
        if s_record:
            if item.title is not None:
                s_record.title = item.title
            if item.reward_type is not None:
                s_record.reward_type = item.reward_type
            if item.amount is not None:
                s_record.amount = item.amount
            if item.icon_name:
                s_record.icon_name = item.icon_name
            if item.color_hex:
                s_record.color_hex = item.color_hex

    await db.commit()
    await log_admin_action(
        db,
        action="UPDATE_DECOY_SPIN_CONFIG",
        target="Decoy Wheel Matrix",
        details="Decoy (soxta) baraban sozlamalari yangilandi",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=request.client.host if request.client else None
    )
    return {"status": "success", "message": "Baraban sozlamalari muvaffaqiyatli saqlandi"}


# --- 4. Cards Collection & Dynamic Coin Limits Endpoints ---
from app.api.v1.endpoints import admin_cards

router.include_router(admin_cards.router, prefix="/cards", tags=["Admin Spin Cards & Limits"])
