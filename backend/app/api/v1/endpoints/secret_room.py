import re
import random
import json
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select, func, or_, update, case, and_, String, delete
from app.models.user_spin_inventory import UserSpinInventory
from app.models.prize_catalog import PrizeCatalogItem
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.v1.endpoints.users import invalidate_leaderboard_cache

from app.db.session import get_db
from app.core.config import settings
from app.core.security import (
    require_secret_room_access,
    log_admin_action,
    hash_password,
    verify_password,
    verify_stealth_passkey
)
from app.models.admin_user import AdminUser, AdminPermission
from app.models.spin_reward import SpinRewardSecret, SpinRewardDecoy
from app.models.user import User
from app.models.task import Task
from app.models.user_task import UserTask
from app.models.system_setting import SystemSetting
from app.schemas.admin import (
    SecretRewardResponse,
    SecretRewardMatrixUpdateRequest,
    SecretCardOddsUpdateRequest,
    SecretUserVipRequest,
    SecretForceUnlockRequest,
    SecretTargetedDropRequest,
    RiggedOddsMatrixResponse,
    SuperAdminCreateRequest,
    AdminChangePasswordRequest,
    StealthPasskeyUpdateRequest,
    AdminUserItemResponse
)
from app.schemas.cards import CardDropLimitsUpdateRequest
from app.services.excel_export_service import excel_export_service
from app.services.secret_cards_service import secret_cards_service
from app.services.tasks.task_report_service import task_report_service
from app.services.tasks.task_service import normalize_task_url, extract_youtube_video_id
from app.services.tasks.telegram_verifier import extract_telegram_chat_id
from app.services.bot_menu_service import bot_menu_service
from app.services.mandatory_subscription_service import mandatory_sub_service


router = APIRouter()


def _get_client_ip(req: Optional[Request]) -> Optional[str]:
    """Safely extract client IP address without NoneType AttributeError."""
    if req and hasattr(req, "client") and req.client:
        return req.client.host
    return None


# --- 1. True RNG Probability Matrix (Secret Room Exclusive) ---
@router.get("/spin/matrix", response_model=List[SecretRewardResponse])
async def get_secret_spin_matrix(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    True RNG probability matrix.
    Only accessible via Secret Room with stealth_master authentication.
    Calculates exact mathematical drop percentages based on active weights.
    """
    stmt = select(SpinRewardSecret).order_by(SpinRewardSecret.slot_index.asc())
    res = await db.execute(stmt)
    rewards = res.scalars().all()

    def is_eligible_for_drop(r) -> bool:
        if not r.is_active:
            return False
        if (r.probability_weight or 0.0) <= 0.0:
            return False
        if r.daily_max_drop == 0:
            return False
        if getattr(r, "weekly_max_drop", -1) == 0:
            return False
        if getattr(r, "monthly_max_drop", -1) == 0:
            return False
        return True

    total_weight = sum(r.probability_weight for r in rewards if is_eligible_for_drop(r)) or 1.0

    result = []
    for r in rewards:
        eligible = is_eligible_for_drop(r)
        real_pct = round((r.probability_weight / total_weight * 100), 2) if eligible else 0.0
        result.append(SecretRewardResponse(
            id=r.id,
            slot_index=r.slot_index,
            title=r.title,
            reward_type=r.reward_type,
            amount=r.amount,
            tier=getattr(r, "tier", "normal") or ("high" if r.slot_index in [3, 6, 9, 12, 15] else "normal"),
            probability_weight=r.probability_weight,
            real_percentage=real_pct,
            daily_max_drop=r.daily_max_drop if r.daily_max_drop is not None else -1,
            current_day_drops=r.current_day_drops or 0,
            weekly_max_drop=getattr(r, "weekly_max_drop", -1) if getattr(r, "weekly_max_drop", -1) is not None else -1,
            current_week_drops=getattr(r, "current_week_drops", 0) or 0,
            monthly_max_drop=getattr(r, "monthly_max_drop", -1) if getattr(r, "monthly_max_drop", -1) is not None else -1,
            current_month_drops=getattr(r, "current_month_drops", 0) or 0,
            is_active=r.is_active,
            icon_name=r.icon_name,
            color_hex=r.color_hex
        ))
    return result


@router.put("/spin/matrix")
async def update_secret_spin_matrix(
    data: SecretRewardMatrixUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Update True RNG weights, daily caps, and active status for all 15 sectors.
    Completely isolated from the public/decoy display.
    """
    for item in data.rewards:
        stmt = select(SpinRewardSecret).where(SpinRewardSecret.slot_index == item.slot_index)
        res = await db.execute(stmt)
        record = res.scalar_one_or_none()

        if record:
            record.title = item.title
            record.reward_type = item.reward_type
            record.amount = item.amount
            record.probability_weight = item.probability_weight
            record.daily_max_drop = item.daily_max_drop
            if item.weekly_max_drop is not None:
                record.weekly_max_drop = item.weekly_max_drop
            if item.monthly_max_drop is not None:
                record.monthly_max_drop = item.monthly_max_drop
            record.is_active = item.is_active
            if item.icon_name:
                record.icon_name = item.icon_name
            if item.color_hex:
                record.color_hex = item.color_hex

            # Synchronize Decoy display (title, reward_type, amount, icon, color) so player's wheel matches visually
            d_stmt = select(SpinRewardDecoy).where(SpinRewardDecoy.slot_index == item.slot_index)
            d_res = await db.execute(d_stmt)
            d_record = d_res.scalar_one_or_none()
            if d_record:
                if item.title is not None:
                    d_record.title = item.title
                if item.reward_type is not None:
                    d_record.reward_type = item.reward_type
                if item.amount is not None:
                    d_record.amount = item.amount
                if item.icon_name:
                    d_record.icon_name = item.icon_name
                if item.color_hex:
                    d_record.color_hex = item.color_hex

            # Synchronize PrizeCatalogItem so future daily rotation doesn't overwrite Super Admin's weights
            cat_stmt = select(PrizeCatalogItem).where(
                or_(
                    PrizeCatalogItem.title == item.title,
                    and_(PrizeCatalogItem.reward_type == item.reward_type, PrizeCatalogItem.amount == item.amount)
                )
            )
            cat_res = await db.execute(cat_stmt)
            for cat_item in cat_res.scalars().all():
                cat_item.default_weight = item.probability_weight
                cat_item.daily_max_drop = item.daily_max_drop
                cat_item.is_active = item.is_active

    await db.commit()
    await log_admin_action(
        db,
        action="UPDATE_SECRET_SPIN_MATRIX",
        target="Secret Wheel Matrix",
        details="Haqiqiy baraban ehtimollik matritsasi yangilandi",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=_get_client_ip(request)
    )
    return {"status": "success", "message": "Haqiqiy baraban matritsasi yangilandi"}


class SpinDeliveryActionRequest(BaseModel):
    admin_notes: Optional[str] = Field(None, max_length=255, description="Midasbuy receipt / order ID or reason")


# --- 1B. Spin Deliveries & Reward Fulfillment (Secret Room Exclusive) ---
@router.get("/spin/deliveries")
async def get_spin_deliveries(
    status_filter: Optional[str] = Query("all", description="all, pending, delivered, rejected, available"),
    reward_type: Optional[str] = Query("all", description="all, uc, ticket, booster, item"),
    search: Optional[str] = Query(None, description="Search PUBG ID, Telegram ID, Voucher code or IGN"),
    page: int = Query(1, ge=1),
    limit: int = Query(30, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    List of player rewards won from Omad Barabani.
    Filterable by status (e.g. pending UC deliveries), reward type, and searchable by PUBG ID or Voucher.
    """
    stmt = (
        select(UserSpinInventory, User)
        .join(User, UserSpinInventory.user_id == User.id)
        .order_by(UserSpinInventory.created_at.desc())
    )

    if status_filter and status_filter != "all":
        stmt = stmt.where(UserSpinInventory.status == status_filter)

    if reward_type and reward_type != "all":
        stmt = stmt.where(UserSpinInventory.reward_type == reward_type)

    if search and search.strip():
        s = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                UserSpinInventory.voucher_code.ilike(s),
                UserSpinInventory.notes.ilike(s),
                User.pubg_id.ilike(s),
                User.in_game_name.ilike(s),
                User.username.ilike(s),
                UserSpinInventory.telegram_id.cast(String).ilike(s)
            )
        )

    # Calculate overall stats
    stats_stmt = select(
        func.count(UserSpinInventory.id).label("total"),
        func.count(case((UserSpinInventory.status == "pending", 1))).label("pending_count"),
        func.count(case((UserSpinInventory.status == "delivered", 1))).label("delivered_count"),
        func.coalesce(func.sum(case((and_(UserSpinInventory.reward_type == "uc", UserSpinInventory.status == "pending"), UserSpinInventory.amount))), 0).label("pending_uc"),
        func.coalesce(func.sum(case((and_(UserSpinInventory.reward_type == "uc", UserSpinInventory.status == "delivered"), UserSpinInventory.amount))), 0).label("delivered_uc")
    )
    stats_res = await db.execute(stats_stmt)
    stats_row = stats_res.first()

    # Pagination
    total_matches_stmt = select(func.count()).select_from(stmt.subquery())
    total_res = await db.execute(total_matches_stmt)
    total_matched = total_res.scalar() or 0

    offset = (page - 1) * limit
    paged_stmt = stmt.offset(offset).limit(limit)
    res = await db.execute(paged_stmt)
    rows = res.all()

    deliveries = []
    for inv, u in rows:
        deliveries.append({
            "id": inv.id,
            "user_id": inv.user_id,
            "telegram_id": inv.telegram_id,
            "reward_type": inv.reward_type,
            "title": inv.title,
            "amount": inv.amount,
            "status": inv.status,
            "voucher_code": inv.voucher_code,
            "notes": inv.notes,
            "admin_notes": inv.admin_notes,
            "icon_name": inv.icon_name,
            "color_hex": inv.color_hex,
            "delivered_at": inv.delivered_at.isoformat() if inv.delivered_at else None,
            "created_at": inv.created_at.isoformat() if inv.created_at else None,
            "user": {
                "id": u.id,
                "telegram_id": u.telegram_id,
                "username": u.username,
                "pubg_id": u.pubg_id,
                "in_game_name": u.in_game_name,
                "avatar_url": u.avatar_url,
                "coins": getattr(u, "coins", 0),
                "elo_rating": float(getattr(u, "coins", 0))
            }
        })

    return {
        "success": True,
        "total": total_matched,
        "page": page,
        "limit": limit,
        "stats": {
            "total_count": stats_row.total if stats_row else 0,
            "pending_count": stats_row.pending_count if stats_row else 0,
            "delivered_count": stats_row.delivered_count if stats_row else 0,
            "pending_uc_sum": float(stats_row.pending_uc if stats_row else 0),
            "delivered_uc_sum": float(stats_row.delivered_uc if stats_row else 0),
        },
        "deliveries": deliveries
    }


@router.post("/spin/deliveries/{delivery_id}/deliver")
async def mark_spin_delivery_completed(
    delivery_id: int,
    payload: SpinDeliveryActionRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    stmt = (
        select(UserSpinInventory, User)
        .join(User, UserSpinInventory.user_id == User.id)
        .where(UserSpinInventory.id == delivery_id)
    )
    res = await db.execute(stmt)
    row = res.first()
    if not row:
        raise HTTPException(status_code=404, detail="Sovrin arizasi topilmadi")

    inv, u = row
    inv.status = "delivered"
    inv.delivered_at = datetime.utcnow()
    if payload.admin_notes:
        inv.admin_notes = payload.admin_notes.strip()

    await db.commit()
    await db.refresh(inv)

    await log_admin_action(
        db,
        action="DELIVER_SPIN_REWARD",
        target=f"Reward #{inv.id} ({inv.voucher_code})",
        details=f"{inv.title} o'yinchi {u.pubg_id or u.telegram_id} ga Midasbuy orqali yetkazildi. Chek: {inv.admin_notes or 'Izohsiz'}",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=_get_client_ip(request)
    )

    return {
        "success": True,
        "message": f"{inv.title} muvaffaqiyatli 'Yetkazildi' deb belgilandi",
        "delivery": {
            "id": inv.id,
            "status": inv.status,
            "admin_notes": inv.admin_notes,
            "delivered_at": inv.delivered_at.isoformat() if inv.delivered_at else None
        }
    }


@router.post("/spin/deliveries/{delivery_id}/reject")
async def reject_spin_delivery(
    delivery_id: int,
    payload: SpinDeliveryActionRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    stmt = (
        select(UserSpinInventory, User)
        .join(User, UserSpinInventory.user_id == User.id)
        .where(UserSpinInventory.id == delivery_id)
    )
    res = await db.execute(stmt)
    row = res.first()
    if not row:
        raise HTTPException(status_code=404, detail="Sovrin arizasi topilmadi")

    inv, u = row
    inv.status = "rejected"
    if payload.admin_notes:
        inv.admin_notes = payload.admin_notes.strip()

    await db.commit()
    await db.refresh(inv)

    await log_admin_action(
        db,
        action="REJECT_SPIN_REWARD",
        target=f"Reward #{inv.id} ({inv.voucher_code})",
        details=f"{inv.title} rad etildi. Sabab: {inv.admin_notes or 'Nomalum'}",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=_get_client_ip(request)
    )

    return {"success": True, "message": "Sovrin rad etildi", "id": inv.id, "status": "rejected"}


@router.post("/spin/deliveries/{delivery_id}/reset-pending")
async def reset_spin_delivery_pending(
    delivery_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    stmt = select(UserSpinInventory).where(UserSpinInventory.id == delivery_id)
    res = await db.execute(stmt)
    inv = res.scalar_one_or_none()
    if not inv:
        raise HTTPException(status_code=404, detail="Sovrin topilmadi")

    inv.status = "pending"
    inv.delivered_at = None

    await db.commit()
    await db.refresh(inv)

    await log_admin_action(
        db,
        action="RESET_SPIN_REWARD_PENDING",
        target=f"Reward #{inv.id}",
        details=f"{inv.title} holati 'pending' ga qaytarildi",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=_get_client_ip(request)
    )

    return {"success": True, "message": "Holat 'Kutilmoqda' ga qaytarildi", "id": inv.id, "status": "pending"}


# --- 2. Full User Intel Database ---
@router.get("/users")
async def get_users_intel(
    search: Optional[str] = Query(None, description="Search PUBG ID, IGN, Username or Telegram ID"),
    server: Optional[str] = Query(None, description="Yevropa, Osiyo, Yaqin Sharq"),
    is_banned: Optional[bool] = Query(None),
    page: int = Query(1, ge=1),
    limit: int = Query(30, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """Full user intel table with filtering and pagination."""
    query = select(User).order_by(User.id.desc())

    if search:
        query = query.where(
            or_(
                func.cast(User.telegram_id, String).ilike(f"%{search}%"),
                User.pubg_id.ilike(f"%{search}%"),
                User.in_game_name.ilike(f"%{search}%"),
                User.username.ilike(f"%{search}%")
            )
        )

    if server:
        query = query.where(User.server == server)

    if is_banned is not None:
        query = query.where(User.is_banned == is_banned)

    # Count
    count_stmt = select(func.count(User.id))
    if search:
        count_stmt = count_stmt.where(
            or_(
                func.cast(User.telegram_id, String).ilike(f"%{search}%"),
                User.pubg_id.ilike(f"%{search}%"),
                User.in_game_name.ilike(f"%{search}%"),
                User.username.ilike(f"%{search}%")
            )
        )
    if server:
        count_stmt = count_stmt.where(User.server == server)
    if is_banned is not None:
        count_stmt = count_stmt.where(User.is_banned == is_banned)

    total_count = await db.scalar(count_stmt) or 0

    # Paginate
    offset = (page - 1) * limit
    res = await db.execute(query.offset(offset).limit(limit))
    users = res.scalars().all()

    items = []
    for u in users:
        total_m = getattr(u, 'matches_played', 0)
        wr = 0.0
        items.append({
            "id": u.id,
            "telegram_id": u.telegram_id,
            "username": u.username,
            "first_name": u.first_name,
            "pubg_id": u.pubg_id,
            "in_game_name": u.in_game_name,
            "server": u.server,
            "device": u.device,
            "play_style": u.play_style,
            "coins": u.coins or 0,
            "bonus_spins": u.bonus_spins or 0,
            "elo_rating": float(u.coins or 0),
            "matches_played": total_m,
            "wins": getattr(u, 'wins', 0),
            "losses": getattr(u, 'losses', 0),
            "win_rate": wr,
            "weekly_penalties_count": getattr(u, 'weekly_penalties_count', 0),
            "is_banned": u.is_banned,
            "role": u.role,
            "created_at": u.created_at.isoformat() if u.created_at else None,
            "updated_at": u.updated_at.isoformat() if u.updated_at else None
        })

    return {
        "items": items,
        "total": total_count,
        "page": page,
        "limit": limit,
        "total_pages": (total_count + limit - 1) // limit
    }


@router.patch("/users/{user_id}/ban")
async def toggle_user_ban(
    user_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """Toggle ban status on a user."""
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Foydalanuvchi topilmadi")

    user.is_banned = not user.is_banned
    await db.commit()

    await log_admin_action(
        db,
        action="BAN_TOGGLE",
        target=f"User #{user.id} ({user.pubg_id})",
        details=f"Ban holati: {user.is_banned}",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=_get_client_ip(request)
    )
    return {"status": "success", "user_id": user.id, "is_banned": user.is_banned}


@router.patch("/users/{user_id}/adjust-coins")
@router.patch("/users/{user_id}/elo")
async def adjust_user_coins(
    user_id: int,
    delta: float = Query(..., description="Positive or negative coins change"),
    reason: str = Query("Admin adjustment"),
    request: Request = None,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """Directly adjust player's coins balance and record admin audit log."""
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Foydalanuvchi topilmadi")

    old_coins = user.coins or 0
    user.coins = max(0, int(old_coins + delta))
    if delta > 0:
        user.lifetime_coins = (user.lifetime_coins or 0) + delta
    await db.commit()
    invalidate_leaderboard_cache()

    await log_admin_action(
        db,
        action="ADJUST_COINS",
        target=f"User #{user.id} ({user.pubg_id or user.telegram_id})",
        details=f"Coins: {old_coins} -> {user.coins} (delta: {delta}). Sabab: {reason}",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=_get_client_ip(request)
    )
    return {"status": "success", "user_id": user.id, "new_elo": float(user.coins), "new_coins": user.coins}


# --- Request Models for Leaderboard & Ghost Players Management ---
class DirectSetCoinsRequest(BaseModel):
    coins: int = Field(..., ge=0, description="Yangi aniq tanga balansi")
    reason: Optional[str] = Field("Bosh Administrator tomonidan aniq o'rnatildi", description="Sababi")


class BoostUserRankRequest(BaseModel):
    target_rank: int = Field(..., ge=1, le=100, description="Maqsadli o'rin (masalan: 1, 3, 5, 10)")
    extra_coins: int = Field(2000, ge=0, description="O'sha o'rindan qancha tanga ko'p bo'lishi kerak")
    reason: Optional[str] = Field("Bosh Administrator reyting injeksiyasi", description="Sababi")


class BulkCoinAirdropRequest(BaseModel):
    amount: int = Field(..., description="Har bir o'yinchiga qo'shiladigan tanga miqdori")
    target_filter: str = Field("all", description="all, real_only, bots_only")
    reason: Optional[str] = Field("Ommaviy tanga airdropi", description="Sababi")


class GenerateGhostPlayersRequest(BaseModel):
    count: int = Field(10, ge=1, le=50, description="Generatsiya qilinadigan botlar soni (1-50)")
    min_coins: int = Field(15000, ge=0, description="Minimal tanga")
    max_coins: int = Field(350000, ge=0, description="Maksimal tanga")


class ToggleGhostVisibilityRequest(BaseModel):
    show_in_leaderboard: Optional[bool] = Field(None, description="Reytingda botlarni ko'rsatish: True/False (bo'sh bo'lsa avtomatik teskarisiga o'zgartiriladi)")


GHOST_NICKNAMES_POOL = [
    "UZ_SHERO_777", "Bek_TDM_King", "Shadow_Sniper_UZ", "Shohruh_PRO", "Farrux_Kill",
    "Jasur_Pubg", "Ali_Headshot", "Killer_Toshkent", "Samarkand_Sniper", "Cyber_Vampire",
    "NoobMaster_UZ", "Ghost_Shooter", "Legend_Ak47", "M416_Glacier_King", "Buxoro_TDM",
    "Diyor_AWM", "Pubg_Boy_Uz", "Shox_99", "Temur_Malik_UZ", "Sardor_Apex",
    "Xon_TDM", "Beshariq_Sniper", "Uzbek_Warrior", "Toshkent_Beast", "Alisher_Navoiy_Pro",
    "Fayz_Dominator", "Mirzo_Pro", "Rustam_TDM", "Otabek_PUBG", "Zafar_Sniper"
]
GHOST_DEVICES = ["iPhone 15 Pro Max", "iPhone 14 Pro", "Poco X3 Pro", "iPad Pro M2", "Samsung S24 Ultra", "Xiaomi 13T", "Redmi Note 12 Pro", "OnePlus 11"]
GHOST_SERVERS = ["Yevropa", "Yaqin Sharq", "Osiyo"]
GHOST_STYLES = ["Assaulter", "Sniper", "Support", "IGL"]


@router.patch("/users/{user_id}/set-coins")
async def direct_set_user_coins(
    user_id: int,
    data: DirectSetCoinsRequest,
    request: Request = None,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """Directly set a player's exact coins balance."""
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Foydalanuvchi topilmadi")

    old_coins = user.coins or 0
    user.coins = data.coins
    if data.coins > old_coins:
        user.lifetime_coins = (user.lifetime_coins or 0) + (data.coins - old_coins)
    await db.commit()
    invalidate_leaderboard_cache()

    await log_admin_action(
        db,
        action="SET_COINS_EXACT",
        target=f"User #{user.id} ({user.pubg_id or user.telegram_id})",
        details=f"Coins: {old_coins} -> {user.coins} (Aniq belgilandi). Sabab: {data.reason}",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=_get_client_ip(request)
    )
    return {
        "status": "success",
        "user_id": user.id,
        "old_coins": old_coins,
        "new_coins": user.coins,
        "message": f"Foydalanuvchi tangasi aniq {user.coins:,} qilib belgilandi"
    }


@router.post("/leaderboard/boost-rank/{user_id}")
async def boost_user_rank(
    user_id: int,
    data: BoostUserRankRequest,
    request: Request = None,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Boost a user to a specific leaderboard rank (Top 1, Top 3, Top 5, Top 10, etc.)
    Calculates the exact coins needed to overtake the target rank.
    """
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Foydalanuvchi topilmadi")

    # Find the current user at target_rank in the leaderboard
    stmt = (
        select(User.coins)
        .where(User.is_banned == False, User.id != user_id)
        .order_by(User.coins.desc())
        .offset(data.target_rank - 1)
        .limit(1)
    )
    res = await db.execute(stmt)
    target_coins = res.scalar_one_or_none()

    if target_coins is None:
        # If target rank does not exist yet (e.g. fewer players), get the top coins or fallback
        top_res = await db.execute(select(func.max(User.coins)).where(User.is_banned == False))
        max_coins = top_res.scalar_one_or_none() or 0
        target_coins = max_coins if data.target_rank == 1 else max(0, max_coins - 5000)

    needed_coins = target_coins + data.extra_coins
    # Ensure it's higher than the user's current coins
    new_coins = max(user.coins or 0, needed_coins)
    old_coins = user.coins or 0
    user.coins = new_coins
    if new_coins > old_coins:
        user.lifetime_coins = (user.lifetime_coins or 0) + (new_coins - old_coins)
    await db.commit()
    invalidate_leaderboard_cache()

    await log_admin_action(
        db,
        action="BOOST_RANK",
        target=f"User #{user.id} ({user.pubg_id or user.telegram_id})",
        details=f"Rank Boost -> #{data.target_rank}. Coins: {old_coins} -> {user.coins} (+{user.coins - old_coins}). Sabab: {data.reason}",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=_get_client_ip(request)
    )
    return {
        "status": "success",
        "user_id": user.id,
        "target_rank": data.target_rank,
        "old_coins": old_coins,
        "new_coins": user.coins,
        "coins_added": user.coins - old_coins,
        "message": f"Foydalanuvchi muvaffaqiyatli Top-{data.target_rank} o'ringa ko'tarildi ({user.coins:,} FXC)"
    }


@router.post("/users/bulk-airdrop")
async def bulk_coin_airdrop(
    data: BulkCoinAirdropRequest,
    request: Request = None,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """Mass coin injection / airdrop to users."""
    if data.amount <= 0:
        raise HTTPException(status_code=400, detail="Tanga miqdori musbat son bo'lishi kerak")

    stmt = update(User).where(User.is_banned == False)
    if data.target_filter == "real_only":
        stmt = stmt.where(User.is_bot == False)
    elif data.target_filter == "bots_only":
        stmt = stmt.where(User.is_bot == True)

    stmt = stmt.values(
        coins=User.coins + data.amount,
        lifetime_coins=User.lifetime_coins + data.amount
    )
    result = await db.execute(stmt)
    affected_rows = result.rowcount
    await db.commit()
    invalidate_leaderboard_cache()

    await log_admin_action(
        db,
        action="BULK_AIRDROP",
        target=f"Target: {data.target_filter} ({affected_rows} o'yinchi)",
        details=f"Har biriga +{data.amount} tanga tarqatildi. Sabab: {data.reason}",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=_get_client_ip(request)
    )
    return {
        "status": "success",
        "affected_users": affected_rows,
        "amount_per_user": data.amount,
        "target_filter": data.target_filter,
        "message": f"{affected_rows} ta o'yinchiga {data.amount:,} tadan tanga airdrop qilindi!"
    }


@router.get("/ghost-players")
async def get_ghost_players(
    page: int = Query(1, ge=1),
    limit: int = Query(30, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """List all synthetic ghost/bot players."""
    # Check visibility setting
    stmt_setting = select(SystemSetting.value_json).where(SystemSetting.key == "show_ghost_players_in_leaderboard")
    res_setting = await db.execute(stmt_setting)
    val = res_setting.scalar_one_or_none()
    show_ghosts = True
    if val is not None:
        try:
            parsed = json.loads(val) if isinstance(val, str) else val
            show_ghosts = bool(parsed.get("show_in_leaderboard", True)) if isinstance(parsed, dict) else bool(parsed)
        except Exception:
            show_ghosts = True

    total_count = await db.scalar(select(func.count(User.id)).where(User.is_bot == True)) or 0
    stmt = (
        select(User)
        .where(User.is_bot == True)
        .order_by(User.coins.desc())
        .offset((page - 1) * limit)
        .limit(limit)
    )
    res = await db.execute(stmt)
    bots = res.scalars().all()

    items = []
    for b in bots:
        items.append({
            "id": b.id,
            "telegram_id": b.telegram_id,
            "pubg_id": b.pubg_id,
            "in_game_name": b.in_game_name,
            "server": b.server,
            "device": b.device,
            "coins": b.coins,
            "created_at": b.created_at.isoformat() if b.created_at else None
        })

    return {
        "items": items,
        "total": total_count,
        "page": page,
        "limit": limit,
        "show_in_leaderboard": show_ghosts
    }


@router.post("/ghost-players/generate")
async def generate_ghost_players(
    data: GenerateGhostPlayersRequest,
    request: Request = None,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """Generate realistic synthetic players with simulated stats and coins."""
    created_bots = []
    base_neg_tg = -700000000

    # Get max negative telegram_id so we never collide
    min_tg_res = await db.execute(select(func.min(User.telegram_id)).where(User.is_bot == True))
    current_min = min_tg_res.scalar_one_or_none()
    if current_min and current_min < base_neg_tg:
        start_id = current_min - 1
    else:
        start_id = base_neg_tg - 1

    shuffled_names = list(GHOST_NICKNAMES_POOL)
    random.shuffle(shuffled_names)

    created_bot_objects = []
    for i in range(data.count):
        bot_tg_id = start_id - i
        name_base = shuffled_names[i % len(shuffled_names)]
        if i >= len(shuffled_names):
            name_base = f"{name_base}_{random.randint(10, 99)}"

        pubg_id = f"5{random.randint(100000000, 999999999)}"
        coins = random.randint(data.min_coins, data.max_coins)
        device = random.choice(GHOST_DEVICES)
        server = random.choice(GHOST_SERVERS)
        play_style = random.choice(GHOST_STYLES)

        bot = User(
            telegram_id=bot_tg_id,
            username=f"bot_{random.randint(10000, 99999)}",
            first_name=name_base,
            in_game_name=name_base,
            pubg_id=pubg_id,
            server=server,
            device=device,
            play_style=play_style,
            coins=coins,
            lifetime_coins=coins,
            energy=3000,
            bonus_spins=random.randint(0, 5),
            is_bot=True,
            is_banned=False,
            role="user"
        )
        db.add(bot)
        created_bots.append(name_base)
        created_bot_objects.append(bot)

    await db.flush()
    created_bots_summary = [
        {
            "id": b.id,
            "telegram_id": b.telegram_id,
            "in_game_name": b.in_game_name,
            "pubg_id": b.pubg_id,
            "coins": b.coins
        }
        for b in created_bot_objects
    ]
    await db.commit()
    invalidate_leaderboard_cache()

    await log_admin_action(
        db,
        action="GENERATE_GHOST_PLAYERS",
        target=f"{data.count} ta sun'iy bot o'yinchi",
        details=f"Balans oralig'i: {data.min_coins:,} - {data.max_coins:,} FXC",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=_get_client_ip(request)
    )

    return {
        "success": True,
        "status": "success",
        "generated_count": len(created_bots),
        "bots": created_bots_summary,
        "names_sample": created_bots[:5],
        "message": f"{len(created_bots)} ta yangi sun'iy PUBG bot o'yinchilari muvaffaqiyatli yaratildi!"
    }


@router.post("/ghost-players/toggle-visibility")
async def toggle_ghost_visibility(
    data: Optional[ToggleGhostVisibilityRequest] = None,
    request: Request = None,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """Toggle visibility of ghost bot players in the public leaderboard."""
    stmt = select(SystemSetting).where(SystemSetting.key == "show_ghost_players_in_leaderboard")
    res = await db.execute(stmt)
    setting = res.scalar_one_or_none()

    current_val = False
    if setting and setting.value_json:
        try:
            current_val = json.loads(setting.value_json).get("show_in_leaderboard", False)
        except Exception:
            current_val = False

    target_val = data.show_in_leaderboard if (data and data.show_in_leaderboard is not None) else not current_val

    val_json = json.dumps({"show_in_leaderboard": target_val})
    if setting:
        setting.value_json = val_json
        setting.updated_by = admin.username or str(admin.telegram_id)
    else:
        setting = SystemSetting(
            key="show_ghost_players_in_leaderboard",
            value_json=val_json,
            updated_by=admin.username or str(admin.telegram_id)
        )
        db.add(setting)

    await db.commit()
    invalidate_leaderboard_cache()

    status_str = "YOQILDI (Ko'rsatilmoqda)" if target_val else "O'CHIRILDI (Yashirildi)"
    await log_admin_action(
        db,
        action="TOGGLE_GHOST_VISIBILITY",
        target="Leaderboard Ghost Players",
        details=f"Holat: {status_str}",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=_get_client_ip(request)
    )

    return {
        "success": True,
        "status": "success",
        "show_ghost_players": target_val,
        "show_in_leaderboard": target_val,
        "message": f"Sun'iy botlarning reytingdagi ko'rinishi: {status_str}"
    }


@router.delete("/ghost-players/{bot_id}")
async def delete_ghost_player(
    bot_id: int,
    request: Request = None,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """Delete a specific ghost player."""
    bot = await db.get(User, bot_id)
    if not bot or not getattr(bot, "is_bot", False):
        raise HTTPException(status_code=404, detail="Sun'iy o'yinchi topilmadi")

    name = bot.in_game_name or bot.username
    await db.delete(bot)
    await db.commit()
    invalidate_leaderboard_cache()

    await log_admin_action(
        db,
        action="DELETE_GHOST_PLAYER",
        target=f"Bot #{bot_id} ({name})",
        details="Bot o'chirildi",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=_get_client_ip(request)
    )
    return {"success": True, "status": "success", "message": f"'{name}' bot o'yinchisi o'chirildi"}


@router.delete("/ghost-players")
async def delete_all_ghost_players(
    request: Request = None,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """Delete all ghost bot players from the database."""
    stmt = delete(User).where(User.is_bot == True)
    res = await db.execute(stmt)
    deleted_count = res.rowcount
    await db.commit()
    invalidate_leaderboard_cache()

    await log_admin_action(
        db,
        action="DELETE_ALL_GHOST_PLAYERS",
        target="All Ghost Players",
        details=f"{deleted_count} ta bot o'chirildi",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=_get_client_ip(request)
    )
    return {
        "success": True,
        "status": "success",
        "deleted_count": deleted_count,
        "message": f"Barcha {deleted_count} ta sun'iy bot o'yinchilar bazadan muvaffaqiyatli o'chirildi"
    }
    return {"status": "success", "deleted_count": deleted_count, "message": f"Barcha {deleted_count} ta bot o'yinchilar o'chirildi"}


@router.get("/leaderboard/overview")
async def get_secret_leaderboard_overview(
    limit: int = Query(25, ge=5, le=100),
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Live Leaderboard overview for Secret Room.
    Shows top players (both real & bot), real/bot counts, and visibility state.
    """
    stmt = select(User).where(User.is_banned == False).order_by(User.coins.desc()).limit(limit)
    res = await db.execute(stmt)
    users = res.scalars().all()

    top_list = []
    for idx, u in enumerate(users):
        top_list.append({
            "rank": idx + 1,
            "id": u.id,
            "telegram_id": u.telegram_id,
            "pubg_id": u.pubg_id,
            "in_game_name": u.in_game_name,
            "coins": u.coins,
            "server": u.server,
            "device": u.device,
            "is_bot": bool(getattr(u, "is_bot", False))
        })

    total_real = await db.scalar(select(func.count(User.id)).where(User.is_bot == False)) or 0
    total_bots = await db.scalar(select(func.count(User.id)).where(User.is_bot == True)) or 0
    total_coins = await db.scalar(select(func.sum(User.coins))) or 0

    # Visibility setting
    stmt_setting = select(SystemSetting.value_json).where(SystemSetting.key == "show_ghost_players_in_leaderboard")
    res_setting = await db.execute(stmt_setting)
    val = res_setting.scalar_one_or_none()
    show_ghosts = True
    if val is not None:
        try:
            parsed = json.loads(val) if isinstance(val, str) else val
            show_ghosts = bool(parsed.get("show_in_leaderboard", True)) if isinstance(parsed, dict) else bool(parsed)
        except Exception:
            show_ghosts = True

    return {
        "top_players": top_list,
        "total_real_users": total_real,
        "total_bot_users": total_bots,
        "total_circulating_coins": total_coins,
        "show_ghost_players": show_ghosts
    }


# --- 3. Streaming Excel (.xlsx) / CSV Intel Export ---
@router.get("/users/export")
async def export_users(
    format: str = Query("xlsx", description="xlsx or csv"),
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Stream full user intel as Excel (.xlsx) or CSV.
    Memory-efficient streaming generator suitable for Render.com's 512MB RAM constraint.
    """
    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    if format == "csv":
        csv_buffer = await excel_export_service.generate_users_csv(db)
        return StreamingResponse(
            iter([csv_buffer.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": f"attachment; filename=fxtdm_users_{timestamp}.csv"}
        )

    # Default XLSX
    excel_buffer = await excel_export_service.generate_users_excel(db)
    return StreamingResponse(
        iter([excel_buffer.getvalue()]),
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f"attachment; filename=fxtdm_users_intel_{timestamp}.xlsx"}
    )


@router.post("/users/export-telegram")
async def export_users_to_telegram(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Generate users Excel report and send directly to the Admin's private Telegram chat.
    Bypasses mobile Telegram Mini App WebView blob download limitations.
    """
    from app.bot.bot import bot
    from aiogram.types import BufferedInputFile

    if not bot:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Telegram Bot faol emas yoki token ulanmagan"
        )

    timestamp = datetime.now().strftime("%Y%m%d_%H%M")
    excel_buffer = await excel_export_service.generate_users_excel(db)
    file_bytes = excel_buffer.getvalue()

    input_file = BufferedInputFile(
        file_bytes,
        filename=f"fxtdm_users_intel_{timestamp}.xlsx"
    )
    caption = (
        f"📊 <b>FX ARENA — Foydalanuvchilar To'liq Bazasi (Excel)</b>\n\n"
        f"📅 Eksport vaqti: <code>{datetime.now().strftime('%Y-%m-%d %H:%M')}</code>\n"
        f"👑 Administrator: <b>{admin.full_name or admin.username}</b>\n"
        f"📁 Fayl hajmi: <code>{len(file_bytes) / 1024:.1f} KB</code>\n\n"
        f"🔒 <i>Ushbu ma'lumotlar faqat Bosh Administrator uchun maxfiy hisoblanadi.</i>"
    )
    try:
        await bot.send_document(
            chat_id=admin.telegram_id,
            document=input_file,
            caption=caption,
            parse_mode="HTML"
        )
    except Exception as tg_err:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Telegramga fayl yuborishda xatolik: {str(tg_err)}"
        )

    return {
        "status": "success",
        "message": f"Excel hisobot shaxsiy Telegram botingizga yuborildi ({len(file_bytes) / 1024:.1f} KB)!",
        "timestamp": timestamp
    }


# --- 4. Emergency Kill-Switch & Maintenance Mode ---
@router.get("/emergency/status")
async def get_emergency_status(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """Check emergency maintenance mode status."""
    stmt = select(SystemSetting).where(SystemSetting.key == "maintenance_mode")
    res = await db.execute(stmt)
    st = res.scalar_one_or_none()
    if not st:
        return {"is_enabled": False, "message": ""}
    import json
    return json.loads(st.value_json)


@router.post("/emergency/toggle")
async def toggle_emergency_mode(
    is_enabled: bool,
    message: Optional[str] = "Texnik ishlar olib borilmoqda. Tez orada qaytamiz!",
    request: Request = None,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """Toggle platform-wide emergency maintenance mode."""
    import json
    payload = {"is_enabled": is_enabled, "message": message}
    stmt = select(SystemSetting).where(SystemSetting.key == "maintenance_mode")
    res = await db.execute(stmt)
    st = res.scalar_one_or_none()

    if st:
        st.value_json = json.dumps(payload, ensure_ascii=False)
        st.updated_by = admin.username or str(admin.telegram_id)
    else:
        st = SystemSetting(
            key="maintenance_mode",
            value_json=json.dumps(payload, ensure_ascii=False),
            updated_by=admin.username or str(admin.telegram_id)
        )
        db.add(st)

    await db.commit()
    await log_admin_action(
        db,
        action="EMERGENCY_KILLSWITCH",
        target="Platform Maintenance",
        details=f"Maintenance Mode: {is_enabled}. Xabar: {message}",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=_get_client_ip(request)
    )
    return {"status": "success", "maintenance_mode": payload}


# --- 5. Secret Stealth Cards & 4-Tier Odds Management ---
@router.get("/cards/rigged-odds", response_model=RiggedOddsMatrixResponse)
async def get_secret_cards_rigged_odds(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Super Admin Secret Stealth Room:
    Returns the complete 4-tier probability matrix ('high', 'medium', 'low', 'zero').
    Zero-tier cards have strictly 0.0% drop probability.
    """
    matrix = await secret_cards_service.get_rigged_odds_matrix(db)
    return matrix


@router.put("/cards/rigged-odds")
async def update_secret_cards_rigged_odds(
    data: SecretCardOddsUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Super Admin Secret Stealth Room:
    Update 4-tier odds per card ('high', 'medium', 'low', 'zero') and custom tier weights.
    Zero-tier cards are completely removed from drawing pool (0% chance).
    """
    admin_name = admin.full_name or admin.username or f"admin_{admin.id}"
    cards_list_dicts = [item.model_dump() for item in data.cards] if data.cards else None

    matrix = await secret_cards_service.update_rigged_odds_matrix(
        db=db,
        card_odds=data.card_odds,
        cards_list=cards_list_dicts,
        tier_weights=data.tier_weights,
        admin_name=admin_name
    )

    await log_admin_action(
        db,
        action="UPDATE_SECRET_CARDS_RIGGED_ODDS",
        target="Secret Cards Odds Matrix",
        details=f"4-darajali kartalar ehtimollik matritsasi yangilandi. Faol vazn: {matrix.get('total_active_weight')}",
        admin_id=admin.id,
        admin_name=admin_name,
        ip_address=_get_client_ip(request)
    )

    return {
        "status": "success",
        "message": "4-darajali kartalar ehtimollik matritsasi muvaffaqiyatli saqlandi",
        "matrix": matrix
    }


@router.get("/cards/limits")
async def get_secret_cards_limits(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Super Admin Secret Stealth Room:
    Returns multi-tier drop limits (daily, weekly, monthly) and live counters.
    """
    return await secret_cards_service.get_card_limits_telemetry(db)


@router.put("/cards/limits")
async def update_secret_cards_limits(
    data: CardDropLimitsUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Super Admin Secret Stealth Room:
    Update multi-tier drop limits (daily, weekly, monthly) for rarities and individual cards.
    """
    admin_name = admin.full_name or admin.username or f"admin_{admin.id}"
    await secret_cards_service.update_card_drop_limits_config(
        db=db,
        new_config=data.model_dump(exclude_none=True),
        admin_name=admin_name
    )

    await log_admin_action(
        db,
        action="UPDATE_CARDS_DROP_LIMITS",
        target="Card Drop Multi-Tier Limits",
        details="Kartalar kunlik/haftalik/oylik tushish limitlari yangilandi",
        admin_id=admin.id,
        admin_name=admin_name,
        ip_address=_get_client_ip(request)
    )

    telemetry = await secret_cards_service.get_card_limits_telemetry(db)
    return {
        "status": "success",
        "message": "Kartalar kunlik/haftalik/oylik tushish limitlari muvaffaqiyatli saqlandi",
        "telemetry": telemetry
    }


@router.post("/cards/limits/reset")
async def reset_secret_cards_drop_counters(
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Super Admin Secret Stealth Room:
    Manual reset of all live card drop counters.
    """
    admin_name = admin.full_name or admin.username or f"admin_{admin.id}"
    await secret_cards_service.reset_drop_counters_manual(db, admin_name=admin_name)

    await log_admin_action(
        db,
        action="RESET_CARDS_DROP_COUNTERS",
        target="Card Drop Counters",
        details="Barcha jonli tushish sanagichlari nollashtirildi",
        admin_id=admin.id,
        admin_name=admin_name,
        ip_address=_get_client_ip(request)
    )

    telemetry = await secret_cards_service.get_card_limits_telemetry(db)
    return {
        "status": "success",
        "message": "Barcha karta tushish sanagichlari muvaffaqiyatli nollashtirildi",
        "telemetry": telemetry
    }


@router.get("/cards/user/{telegram_id}")
@router.get("/users/{telegram_id}/cards")
async def get_secret_user_cards_intel(
    telegram_id: int,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Super Admin Secret Stealth Room:
    Search any user by telegram_id and view their VIP status, full 25-card collection state,
    current active card, and targeted drop rig.
    """
    intel = await secret_cards_service.get_user_stealth_intel(db, telegram_id)
    return intel


@router.post("/cards/user/{telegram_id}/vip")
@router.post("/users/{telegram_id}/vip")
async def toggle_secret_user_vip(
    telegram_id: int,
    payload: SecretUserVipRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Super Admin Secret Stealth Room:
    Grant or revoke VIP status for a specific user.
    Persists to SystemSetting `user_vip_{telegram_id}` and updates user role.
    """
    admin_name = admin.full_name or admin.username or f"admin_{admin.id}"
    res = await secret_cards_service.set_user_vip_status(
        db=db,
        telegram_id=telegram_id,
        is_vip=payload.is_vip,
        admin_name=admin_name,
        reason=payload.reason or "Admin VIP toggle"
    )

    await log_admin_action(
        db,
        action="TOGGLE_USER_VIP",
        target=f"User Telegram ID {telegram_id}",
        details=f"VIP status: {payload.is_vip}. Sabab: {payload.reason}",
        admin_id=admin.id,
        admin_name=admin_name,
        ip_address=_get_client_ip(request)
    )

    return {
        "status": "success",
        "message": f"Foydalanuvchi VIP statusi {'berildi' if payload.is_vip else 'bekor qilindi'}",
        **res
    }


@router.post("/cards/user/{telegram_id}/force-unlock")
@router.post("/users/{telegram_id}/force-unlock")
async def force_unlock_user_cards(
    telegram_id: int,
    payload: SecretForceUnlockRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Super Admin Secret Stealth Room:
    Instant Card Force-Unlock:
    Instantly unlocks all 25 cards (all=true) or specified list of card IDs.
    """
    admin_name = admin.full_name or admin.username or f"admin_{admin.id}"
    is_unlock_all = payload.all or bool(payload.unlock_all)
    res = await secret_cards_service.force_unlock_user_cards(
        db=db,
        telegram_id=telegram_id,
        all_cards=is_unlock_all,
        card_ids=payload.card_ids,
        level=payload.level or 1,
        updated_by=admin_name
    )

    await log_admin_action(
        db,
        action="FORCE_UNLOCK_CARDS",
        target=f"User Telegram ID {telegram_id}",
        details=f"Force unlock: all={is_unlock_all}, cards={payload.card_ids}, jami ochilgan={res.get('total_unlocked')}",
        admin_id=admin.id,
        admin_name=admin_name,
        ip_address=_get_client_ip(request)
    )

    return {
        "status": "success",
        "message": "Kartalar muvaffaqiyatli ochildi" if (is_unlock_all or (payload.card_ids and len(payload.card_ids) > 0)) else "Kartalar muvaffaqiyatli qulflandi",
        **res
    }


@router.post("/cards/user/{telegram_id}/targeted-drop")
@router.post("/users/{telegram_id}/targeted-drop")
async def set_secret_user_targeted_drop(
    telegram_id: int,
    payload: SecretTargetedDropRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Super Admin Secret Stealth Room:
    Rig the next card drop for this specific user (`force_card_id`).
    Takes precedence during the next `/cards/draw-random/{telegram_id}` call and auto-clears.
    """
    admin_name = admin.full_name or admin.username or f"admin_{admin.id}"
    res = await secret_cards_service.set_user_targeted_drop(
        db=db,
        telegram_id=telegram_id,
        force_card_id=payload.force_card_id,
        admin_name=admin_name
    )

    action_text = f"Targeted card_id={payload.force_card_id}" if payload.force_card_id else "Targeted drop bekor qilindi"
    await log_admin_action(
        db,
        action="SET_TARGETED_CARD_DROP",
        target=f"User Telegram ID {telegram_id}",
        details=action_text,
        admin_id=admin.id,
        admin_name=admin_name,
        ip_address=_get_client_ip(request)
    )

    return {
        "status": "success",
        "message": "Keyingi tushadigan karta nishoni saqlandi" if payload.force_card_id else "Karta nishoni bekor qilindi",
        **res
    }


_normalize_task_url = normalize_task_url


# =========================================================================
# --- 7. B2B Sponsored Missions, Limit Matrix & Proof Exports (Exclusive) ---
# =========================================================================

class SecretTaskCreate(BaseModel):
    title: str = Field(..., max_length=150)
    description: Optional[str] = Field(None, max_length=500)
    task_type: str = Field(..., description="telegram | youtube | instagram | tiktok | partner")
    action_type: str = Field("account_follow", description="account_follow | post_like | video_watch | channel_join")
    sponsor_name: Optional[str] = Field(None, max_length=128, description="Client or sponsor brand name")
    target_url: str = Field(..., max_length=500)
    target_identifier: Optional[str] = Field(None, max_length=150)
    target_limit: int = Field(1000, ge=0, description="Completion limit (0=unlimited)")
    reward_coins: int = Field(500, ge=0)
    reward_spin_tickets: int = Field(1, ge=0)
    timer_seconds: int = Field(25, ge=5)
    required_watch_seconds: int = Field(30, ge=5)
    icon: str = Field("task_alt")
    badge_text: Optional[str] = Field("SPONSORED")
    is_active: bool = True
    status: str = Field("active", description="active | queued | paused")
    is_auto_switch: bool = True
    queue_order: int = 0


class SecretTaskUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    task_type: Optional[str] = None
    action_type: Optional[str] = None
    sponsor_name: Optional[str] = None
    target_url: Optional[str] = None
    target_identifier: Optional[str] = None
    target_limit: Optional[int] = None
    reward_coins: Optional[int] = None
    reward_spin_tickets: Optional[int] = None
    timer_seconds: Optional[int] = None
    required_watch_seconds: Optional[int] = None
    icon: Optional[str] = None
    badge_text: Optional[str] = None
    is_active: Optional[bool] = None
    status: Optional[str] = None
    is_auto_switch: Optional[bool] = None
    queue_order: Optional[int] = None


@router.get("/tasks")
async def list_secret_tasks(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Super Admin Secret Stealth Room:
    List all B2B sponsored tasks with real-time completion telemetry, limits,
    queue status, and proof counters.
    """
    stmt = select(Task).order_by(Task.queue_order.asc(), Task.id.desc())
    res = await db.execute(stmt)
    tasks = res.scalars().all()

    # Query screenshot proofs count and completions per task
    stats_stmt = select(
        UserTask.task_id,
        func.count(UserTask.id).label("total_attempts"),
        func.count().filter(UserTask.status == "completed").label("completed_count"),
        func.count().filter(UserTask.local_screenshot_path != None).label("screenshots_count")
    ).group_by(UserTask.task_id)
    stats_res = await db.execute(stats_stmt)
    stats_map = {
        row.task_id: {
            "total_attempts": row.total_attempts,
            "completed_count": row.completed_count,
            "screenshots_count": row.screenshots_count
        }
        for row in stats_res.all()
    }

    output = []
    total_active = 0
    total_completions_all = 0
    total_screenshots_all = 0

    for t in tasks:
        s = stats_map.get(t.id, {"total_attempts": 0, "completed_count": 0, "screenshots_count": 0})
        total_completions_all += s["completed_count"]
        total_screenshots_all += s["screenshots_count"]
        if t.is_active:
            total_active += 1

        pct = 100.0
        if t.target_limit > 0:
            pct = round(min(100.0, (t.current_completions / t.target_limit) * 100.0), 1)

        output.append({
            "id": t.id,
            "title": t.title,
            "description": t.description,
            "task_type": t.task_type,
            "action_type": t.action_type,
            "sponsor_name": t.sponsor_name,
            "verification_method": t.verification_method,
            "target_url": t.target_url,
            "target_identifier": t.target_identifier,
            "target_limit": t.target_limit,
            "current_completions": t.current_completions,
            "progress_percent": pct,
            "remaining_count": max(0, t.target_limit - t.current_completions) if t.target_limit > 0 else 0,
            "reward_coins": t.reward_coins,
            "reward_spin_tickets": t.reward_spin_tickets,
            "timer_seconds": t.timer_seconds,
            "required_watch_seconds": t.required_watch_seconds,
            "icon": t.icon,
            "badge_text": t.badge_text,
            "is_active": t.is_active,
            "status": t.status,
            "is_auto_switch": t.is_auto_switch,
            "queue_order": t.queue_order,
            "total_attempts": s["total_attempts"],
            "completed_count": s["completed_count"],
            "screenshots_count": s["screenshots_count"],
            "created_at": t.created_at.isoformat() if t.created_at else None
        })

    return {
        "status": "success",
        "summary": {
            "total_tasks": len(tasks),
            "total_active": total_active,
            "total_completions": total_completions_all,
            "total_screenshots": total_screenshots_all
        },
        "tasks": output
    }


@router.post("/tasks")
async def create_secret_task(
    payload: SecretTaskCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Super Admin Secret Stealth Room:
    Create a new B2B sponsored mission with targeted completion limit and auto-switching.
    """
    # Infer verification method
    verification_method = "ai_screenshot"
    if payload.task_type == "telegram":
        verification_method = "telegram_bot"
    elif payload.task_type == "youtube":
        if payload.action_type == "video_watch":
            verification_method = "youtube_inapp"
        else:
            verification_method = "ai_screenshot"
    elif payload.action_type == "video_watch":
        verification_method = "timer_only"

    normalized_url = _normalize_task_url(payload.target_url, payload.task_type)
    target_identifier = payload.target_identifier
    if payload.task_type == "telegram":
        target_identifier = extract_telegram_chat_id(target_identifier or normalized_url)
    elif payload.task_type in ("instagram", "tiktok"):
        if not target_identifier:
            target_identifier = normalized_url.rstrip("/").split("/")[-1].lstrip("@")
    elif payload.task_type == "youtube":
        if payload.action_type == "video_watch":
            target_identifier = extract_youtube_video_id(normalized_url, target_identifier)
        elif not target_identifier:
            target_identifier = normalized_url.rstrip("/").split("/")[-1].lstrip("@")

    new_task = Task(
        title=payload.title,
        description=payload.description,
        task_type=payload.task_type,
        action_type=payload.action_type,
        sponsor_name=payload.sponsor_name,
        verification_method=verification_method,
        target_url=normalized_url,
        target_identifier=target_identifier,
        target_limit=payload.target_limit,
        current_completions=0,
        reward_coins=payload.reward_coins,
        reward_spin_tickets=payload.reward_spin_tickets,
        timer_seconds=payload.timer_seconds,
        required_watch_seconds=payload.required_watch_seconds,
        icon=payload.icon,
        badge_text=payload.badge_text,
        is_active=payload.is_active,
        status=payload.status,
        is_auto_switch=payload.is_auto_switch,
        queue_order=payload.queue_order
    )
    db.add(new_task)
    await db.commit()
    await db.refresh(new_task)

    admin_name = admin.full_name or admin.username or f"admin_{admin.id}"
    await log_admin_action(
        db,
        action="CREATE_B2B_TASK",
        target=f"Task #{new_task.id} ({new_task.title})",
        details=f"Sponsor: {payload.sponsor_name}, Limit: {payload.target_limit}, Type: {payload.task_type}/{payload.action_type}",
        admin_id=admin.id,
        admin_name=admin_name,
        ip_address=_get_client_ip(request)
    )

    return {
        "status": "success",
        "message": f"B2B vazifa #{new_task.id} muvaffaqiyatli yaratildi",
        "task_id": new_task.id
    }


@router.put("/tasks/{task_id}")
async def update_secret_task(
    task_id: int,
    payload: SecretTaskUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Super Admin Secret Stealth Room:
    Update B2B task configuration, limits, sponsor name, or lifecycle status.
    """
    stmt = select(Task).where(Task.id == task_id)
    res = await db.execute(stmt)
    task = res.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vazifa topilmadi")

    update_dict = payload.model_dump(exclude_unset=True)
    task_type = update_dict.get("task_type") or getattr(task, "task_type", "")
    if "target_url" in update_dict and update_dict["target_url"]:
        update_dict["target_url"] = _normalize_task_url(update_dict["target_url"], task_type)

    if task_type == "telegram" and ("target_identifier" in update_dict or "target_url" in update_dict):
        raw_ident = update_dict.get("target_identifier") or update_dict.get("target_url") or task.target_url
        update_dict["target_identifier"] = extract_telegram_chat_id(raw_ident)
    elif task_type == "youtube" and ("target_identifier" in update_dict or "target_url" in update_dict):
        raw_ident = update_dict.get("target_identifier") or ""
        raw_url = update_dict.get("target_url") or task.target_url
        update_dict["target_identifier"] = extract_youtube_video_id(raw_url, raw_ident)

    for k, v in update_dict.items():
        setattr(task, k, v)

    # Sync is_active with status if status was explicitly set
    if "status" in update_dict:
        task.is_active = (task.status == "active")

    await db.commit()

    admin_name = admin.full_name or admin.username or f"admin_{admin.id}"
    await log_admin_action(
        db,
        action="UPDATE_B2B_TASK",
        target=f"Task #{task.id}",
        details=f"Yangilandi: {update_dict}",
        admin_id=admin.id,
        admin_name=admin_name,
        ip_address=_get_client_ip(request)
    )

    return {
        "status": "success",
        "message": f"Vazifa #{task.id} muvaffaqiyatli yangilandi"
    }


@router.delete("/tasks/{task_id}")
async def delete_secret_task(
    task_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Super Admin Secret Stealth Room:
    Deletes a B2B task and associated completions history.
    """
    stmt = select(Task).where(Task.id == task_id)
    res = await db.execute(stmt)
    task = res.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vazifa topilmadi")

    title = task.title
    await db.delete(task)
    await db.commit()

    admin_name = admin.full_name or admin.username or f"admin_{admin.id}"
    await log_admin_action(
        db,
        action="DELETE_B2B_TASK",
        target=f"Task #{task_id}",
        details=f"O'chirildi: {title}",
        admin_id=admin.id,
        admin_name=admin_name,
        ip_address=_get_client_ip(request)
    )

    return {
        "status": "success",
        "message": f"Vazifa #{task_id} muvaffaqiyatli o'chirildi"
    }


@router.post("/tasks/{task_id}/toggle-status")
async def toggle_secret_task_status(
    task_id: int,
    status_to_set: Optional[str] = Query(None, description="active | paused | queued"),
    request: Request = None,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Super Admin Secret Stealth Room:
    Quick 1-click status toggle between active, paused, or queued.
    """
    stmt = select(Task).where(Task.id == task_id)
    res = await db.execute(stmt)
    task = res.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Vazifa topilmadi")

    if status_to_set:
        task.status = status_to_set
    else:
        task.status = "paused" if task.status == "active" else "active"

    task.is_active = (task.status == "active")
    await db.commit()

    admin_name = admin.full_name or admin.username or f"admin_{admin.id}"
    await log_admin_action(
        db,
        action="TOGGLE_TASK_STATUS",
        target=f"Task #{task.id}",
        details=f"Yangi holat: {task.status} (is_active={task.is_active})",
        admin_id=admin.id,
        admin_name=admin_name,
        ip_address=_get_client_ip(request)
    )

    return {
        "status": "success",
        "task_id": task.id,
        "new_status": task.status,
        "is_active": task.is_active
    }


@router.get("/tasks/{task_id}/export-excel")
async def export_task_excel_endpoint(
    task_id: int,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Super Admin Secret Stealth Room:
    Generates and streams high-density client proof Excel report (.xlsx) for this task.
    """
    try:
        buffer, filename = await task_report_service.export_task_excel(db, task_id)
        return StreamingResponse(
            buffer,
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f"attachment; filename={filename}"}
        )
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(val_err))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"Excel eksport xatosi: {str(exc)}")


@router.get("/tasks/{task_id}/export-zip")
async def export_task_zip_endpoint(
    task_id: int,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Super Admin Secret Stealth Room:
    Bundles all client proof screenshots + the master Excel report into a single .ZIP archive.
    """
    try:
        zip_buf, zip_filename = await task_report_service.export_task_zip(db, task_id)
        return StreamingResponse(
            zip_buf,
            media_type="application/zip",
            headers={"Content-Disposition": f"attachment; filename={zip_filename}"}
        )
    except ValueError as val_err:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(val_err))
    except Exception as exc:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=f"ZIP arxiv eksport xatosi: {str(exc)}")


# --- 6. Super Admin Management & Cryptographic Security Endpoints ---
def _validate_password_strength(password: str) -> None:
    """Enforce strict modern password complexity rules."""
    if not password or len(password) < 8:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Parol kamida 8 ta belgidan iborat bo'lishi kerak"
        )
    if not re.search(r"[A-Z]", password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Parolda kamida 1 ta katta harf (A-Z) bo'lishi shart"
        )
    if not re.search(r"[a-z]", password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Parolda kamida 1 ta kichik harf (a-z) bo'lishi shart"
        )
    if not re.search(r"\d", password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Parolda kamida 1 ta raqam (0-9) bo'lishi shart"
        )
    if not re.search(r"[!@#$%^&*(),.?\":{}|<>\-_+=\[\]\\/`~]", password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Parolda kamida 1 ta maxsus belgi (!@#$%^&*...) bo'lishi shart"
        )


@router.get("/admins", response_model=List[AdminUserItemResponse])
async def get_all_admins(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Get all Super Admins and Sub-Admins in the system.
    Only accessible via Secret Room with stealth master privileges.
    """
    stmt = select(AdminUser).order_by(AdminUser.role.asc(), AdminUser.created_at.desc())
    res = await db.execute(stmt)
    admins = res.scalars().all()

    return [
        AdminUserItemResponse(
            id=a.id,
            telegram_id=a.telegram_id,
            username=a.username,
            full_name=a.full_name,
            role=a.role,
            is_active=a.is_active,
            last_login_at=a.last_login_at,
            created_at=a.created_at
        )
        for a in admins
    ]


@router.post("/admins/super")
async def create_or_upgrade_super_admin(
    data: SuperAdminCreateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Add a new Super Admin with complete and absolute system governance.
    Requires password complexity and dual-entry confirmation.
    """
    client_ip = request.client.host if request.client else "unknown"

    if data.password != data.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Kiritilgan yangi parollar bir-biriga mos kelmadi"
        )

    _validate_password_strength(data.password)

    stmt = select(AdminUser).where(AdminUser.telegram_id == data.telegram_id)
    res = await db.execute(stmt)
    existing = res.scalar_one_or_none()

    if existing:
        if existing.role == "super_admin":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Telegram ID {data.telegram_id} allaqachon Super Admin sifatida ro'yxatdan o'tgan"
            )
        # Upgrade existing sub_admin to super_admin
        existing.role = "super_admin"
        existing.is_active = True
        existing.password_hash = hash_password(data.password)
        if data.username:
            existing.username = data.username.replace("@", "").strip()
        if data.full_name:
            existing.full_name = data.full_name.strip()

        # Add wildcard permission
        has_wildcard = any(p.permission_key == "*" for p in existing.permissions)
        if not has_wildcard:
            db.add(AdminPermission(admin_id=existing.id, permission_key="*", is_enabled=True))

        # Synchronize User table role
        stmt_u = select(User).where(User.telegram_id == data.telegram_id)
        res_u = await db.execute(stmt_u)
        user_u = res_u.scalar_one_or_none()
        if user_u:
            user_u.role = "admin"
        else:
            db.add(User(
                telegram_id=data.telegram_id,
                username=existing.username,
                role="admin",
                language="uz",
                coins=10000
            ))

        await db.commit()
        await db.refresh(existing)

        # Register admin in live services
        bot_menu_service.register_admin(data.telegram_id)
        mandatory_sub_service.register_admin(data.telegram_id)

        # Send Telegram notification and update chat keyboard
        try:
            from app.bot.bot import bot
            from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
            admin_url = bot_menu_service.get_admin_url()
            inline_kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🛡️ Admin Panel (Mini App)", web_app=WebAppInfo(url=admin_url))],
                [InlineKeyboardButton(text="🌐 Brauzerda Ochish", url=admin_url)]
            ])
            reply_kb = bot_menu_service.build_main_keyboard(lang="uz", is_admin=True, telegram_id=data.telegram_id)

            await bot.send_message(
                chat_id=data.telegram_id,
                text=(
                    f"👑 <b>Tabriklaymiz! Siz FX ARENA tizimida Bosh Super Admin etib tayinlandingiz.</b>\n\n"
                    f"👤 <b>Admin:</b> {existing.full_name or existing.username or 'Super Admin'}\n"
                    f"🆔 <b>Telegram ID:</b> <code>{data.telegram_id}</code>\n"
                    f"🔑 <b>Kirish parolingiz:</b> <code>{data.password}</code>\n"
                    f"⚡ <b>Boshqaruv huquqi:</b> Mutlaq to'liq nazorat (Wildcard <code>*</code>)\n\n"
                    f"Siz tizimdagi barcha modullar, matchlar, 3D kartalar, True RNG baraban matritsasi va maxfiy xona (Secret Room) ustidan to'liq boshqaruvga egasiz.\n\n"
                    f"Quyidagi tugma orqali boshqaruv paneliga to'g'ridan-to'g'ri kirishingiz mumkin:"
                ),
                reply_markup=inline_kb,
                parse_mode="HTML"
            )
            await bot.send_message(
                chat_id=data.telegram_id,
                text="✅ Chat pastki menyusiga <b>🛡️ Admin Panel</b> boshqaruv tugmasi faollashtirildi.",
                reply_markup=reply_kb,
                parse_mode="HTML"
            )
        except Exception as e:
            pass

        await log_admin_action(
            db,
            action="UPGRADE_TO_SUPER_ADMIN",
            target=f"Admin #{existing.id} ({existing.telegram_id})",
            details="Sub-admin to'liq boshqaruv huquqiga ega Super Adminga aylantirildi",
            admin_id=admin.id,
            admin_name=admin.full_name or admin.username,
            ip_address=client_ip
        )
        return {
            "status": "success",
            "message": f"Telegram ID {data.telegram_id} muvaffaqiyatli Super Adminga ko'tarildi va to'liq tizim boshqaruvi berildi!",
            "admin_id": existing.id
        }

    # Create brand new Super Admin
    clean_username = data.username.replace("@", "").strip() if data.username else None
    new_super_admin = AdminUser(
        telegram_id=data.telegram_id,
        username=clean_username,
        full_name=data.full_name.strip() if data.full_name else f"Super Admin {data.telegram_id}",
        password_hash=hash_password(data.password),
        role="super_admin",
        is_active=True
    )
    db.add(new_super_admin)
    await db.flush()

    # Assign root full governance permission
    db.add(AdminPermission(admin_id=new_super_admin.id, permission_key="*", is_enabled=True))

    # Synchronize User table role
    stmt_u = select(User).where(User.telegram_id == data.telegram_id)
    res_u = await db.execute(stmt_u)
    user_u = res_u.scalar_one_or_none()
    if user_u:
        user_u.role = "admin"
    else:
        db.add(User(
            telegram_id=data.telegram_id,
            username=clean_username,
            role="admin",
            language="uz",
            coins=10000
        ))

    await db.commit()
    await db.refresh(new_super_admin)

    # Register admin in live services
    bot_menu_service.register_admin(data.telegram_id)
    mandatory_sub_service.register_admin(data.telegram_id)

    # Send Telegram notification and update chat keyboard
    try:
        from app.bot.bot import bot
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
        admin_url = bot_menu_service.get_admin_url()
        inline_kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🛡️ Admin Panel (Mini App)", web_app=WebAppInfo(url=admin_url))],
            [InlineKeyboardButton(text="🌐 Brauzerda Ochish", url=admin_url)]
        ])
        reply_kb = bot_menu_service.build_main_keyboard(lang="uz", is_admin=True, telegram_id=data.telegram_id)

        await bot.send_message(
            chat_id=data.telegram_id,
            text=(
                f"👑 <b>Tabriklaymiz! Siz FX ARENA tizimida Bosh Super Admin etib tayinlandingiz.</b>\n\n"
                f"👤 <b>Admin:</b> {new_super_admin.full_name or new_super_admin.username or 'Super Admin'}\n"
                f"🆔 <b>Telegram ID:</b> <code>{data.telegram_id}</code>\n"
                f"🔑 <b>Kirish parolingiz:</b> <code>{data.password}</code>\n"
                f"⚡ <b>Boshqaruv huquqi:</b> Mutlaq to'liq nazorat (Wildcard <code>*</code>)\n\n"
                f"Siz tizimdagi barcha modullar, matchlar, 3D kartalar, True RNG baraban matritsasi va maxfiy xona (Secret Room) ustidan to'liq boshqaruvga egasiz.\n\n"
                f"Quyidagi tugma orqali boshqaruv paneliga to'g'ridan-to'g'ri kirishingiz mumkin:"
            ),
            reply_markup=inline_kb,
            parse_mode="HTML"
        )
        await bot.send_message(
            chat_id=data.telegram_id,
            text="✅ Chat pastki menyusiga <b>🛡️ Admin Panel</b> boshqaruv tugmasi faollashtirildi.",
            reply_markup=reply_kb,
            parse_mode="HTML"
        )
    except Exception as e:
        pass

    await log_admin_action(
        db,
        action="CREATE_SUPER_ADMIN",
        target=f"Super Admin #{new_super_admin.id} ({new_super_admin.telegram_id})",
        details="Yangi Super Admin yaratildi va butun tizim boshqaruvi berildi",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=client_ip
    )

    return {
        "status": "success",
        "message": f"Yangi Super Admin ({new_super_admin.telegram_id}) muvaffaqiyatli qo'shildi. Butun tizim boshqaruvi o'tdi!",
        "admin_id": new_super_admin.id
    }


@router.patch("/admins/{admin_id}/toggle-active")
async def toggle_admin_active_status(
    admin_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """Toggle active/frozen status for an admin with safety checks."""
    client_ip = request.client.host if request.client else "unknown"

    if admin_id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bosh administrator o'z hisobini muzlata olmaydi!"
        )

    stmt = select(AdminUser).where(AdminUser.id == admin_id)
    res = await db.execute(stmt)
    target = res.scalar_one_or_none()

    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Admin topilmadi")

    # Hardcoded protection for root owner 843508714
    if target.telegram_id == 843508714:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Asosiy Tizim Egasi (Root Owner - 843508714) hisobini muzlatib bo'lmaydi!"
        )

    # Safety check: Cannot freeze the last active super admin
    if target.role == "super_admin" and target.is_active:
        cnt_stmt = select(func.count(AdminUser.id)).where(
            AdminUser.role == "super_admin",
            AdminUser.is_active == True
        )
        cnt_res = await db.execute(cnt_stmt)
        active_super_count = cnt_res.scalar() or 0
        if active_super_count <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tizimdagi yagona faol Super Adminni muzlatib bo'lmaydi!"
            )

    target.is_active = not target.is_active
    await db.commit()

    if target.is_active:
        bot_menu_service.register_admin(target.telegram_id)
        mandatory_sub_service.register_admin(target.telegram_id)
    else:
        bot_menu_service.unregister_admin(target.telegram_id)
        mandatory_sub_service.unregister_admin(target.telegram_id)

    action_label = "FAOL" if target.is_active else "MUZLATILDI"
    await log_admin_action(
        db,
        action=f"TOGGLE_ADMIN_{action_label}",
        target=f"Admin #{target.id} ({target.telegram_id})",
        details=f"Admin hisobi holati {action_label} ga o'zgartirildi",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=client_ip
    )

    return {"status": "success", "is_active": target.is_active, "message": f"Admin holati: {action_label}"}


@router.delete("/admins/{admin_id}")
async def delete_admin(
    admin_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """Delete an admin account with root safety checks."""
    client_ip = request.client.host if request.client else "unknown"

    if admin_id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bosh administrator o'z hisobini o'chira olmaydi!"
        )

    stmt = select(AdminUser).where(AdminUser.id == admin_id)
    res = await db.execute(stmt)
    target = res.scalar_one_or_none()

    if not target:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Admin topilmadi")

    # Hardcoded protection for root owner 843508714
    if target.telegram_id == 843508714:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Asosiy Tizim Egasi (Root Owner - 843508714) hisobini butunlay o'chirib bo'lmaydi!"
        )

    # Safety check: Cannot delete the last super admin
    if target.role == "super_admin":
        cnt_stmt = select(func.count(AdminUser.id)).where(AdminUser.role == "super_admin")
        cnt_res = await db.execute(cnt_stmt)
        total_super_count = cnt_res.scalar() or 0
        if total_super_count <= 1:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tizimdagi oxirgi Super Adminni o'chirib bo'lmaydi!"
            )

    target_tg_id = target.telegram_id
    await db.delete(target)
    await db.commit()

    bot_menu_service.unregister_admin(target_tg_id)
    mandatory_sub_service.unregister_admin(target_tg_id)

    await log_admin_action(
        db,
        action="DELETE_ADMIN",
        target=f"Admin #{admin_id} ({target.telegram_id})",
        details=f"{target.role.upper()} hisobi butunlay o'chirildi",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=client_ip
    )

    return {"status": "success", "message": "Admin hisobi muvaffaqiyatli o'chirildi"}


@router.post("/change-password")
async def change_super_admin_password(
    data: AdminChangePasswordRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Change current Super Admin's account password.
    Requires current password verification, new password confirmation, and complexity rules.
    """
    client_ip = request.client.host if request.client else "unknown"

    if not verify_password(data.current_password, admin.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Joriy parol noto'g'ri kiritildi"
        )

    if data.new_password != data.confirm_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Yangi parollar bir-biriga mos kelmadi"
        )

    _validate_password_strength(data.new_password)

    admin.password_hash = hash_password(data.new_password)
    await db.commit()

    await log_admin_action(
        db,
        action="CHANGE_SUPER_ADMIN_PASSWORD",
        target=f"Super Admin #{admin.id} ({admin.telegram_id})",
        details="Super Admin shaxsiy hisob paroli muvaffaqiyatli yangilandi",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=client_ip
    )

    return {"status": "success", "message": "Super Admin paroli muvaffaqiyatli yangilandi!"}


@router.post("/change-stealth-passkey")
async def change_secret_room_stealth_passkey(
    data: StealthPasskeyUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """
    Change the Secret Stealth Master Passkey used to access the Secret Room.
    Enforces dual-entry confirmation and complexity rules. Persists in SystemSetting table.
    """
    client_ip = request.client.host if request.client else "unknown"

    # Get active passkey
    stmt_key = select(SystemSetting).where(SystemSetting.key == "SECRET_ROOM_KEY")
    res_key = await db.execute(stmt_key)
    setting_key = res_key.scalar_one_or_none()
    stored_val = setting_key.value_json if setting_key and setting_key.value_json else None

    clean_curr = (data.current_passkey or "").strip()
    clean_new = (data.new_passkey or "").strip()
    clean_confirm = (data.confirm_passkey or "").strip()

    if not clean_curr or not clean_new or not clean_confirm:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Barcha maydonlarni to'ldirish shart"
        )

    if not verify_stealth_passkey(clean_curr, stored_val):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Joriy Maxfiy Xona stealth kodi noto'g'ri"
        )

    if clean_new != clean_confirm:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Yangi stealth kodlar bir-biriga mos kelmadi"
        )

    if clean_new == clean_curr:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Yangi stealth kod joriy koddan farq qilishi kerak"
        )

    _validate_password_strength(clean_new)
    hashed_new_key = hash_password(clean_new)

    if setting_key:
        setting_key.value_json = hashed_new_key
        setting_key.updated_by = f"Super Admin #{admin.id} ({admin.telegram_id})"
        setting_key.updated_at = datetime.utcnow()
    else:
        setting_key = SystemSetting(
            key="SECRET_ROOM_KEY",
            value_json=hashed_new_key,
            description="Secret Room Master Stealth Passkey (bcrypt)",
            updated_by=f"Super Admin #{admin.id} ({admin.telegram_id})"
        )
        db.add(setting_key)

    await db.commit()

    await log_admin_action(
        db,
        action="CHANGE_STEALTH_PASSKEY",
        target="Secret Room Passkey",
        details="Maxfiy Xona (Secret Room) stealth master kodi yangilandi",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=client_ip
    )

    return {
        "status": "success",
        "message": "Maxfiy Xona (Secret Room) stealth master kodi muvaffaqiyatli yangilandi!"
    }


@router.get("/stealth-passkey-info")
async def get_stealth_passkey_info(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access)
):
    """Get metadata about the current Stealth Passkey status without revealing plaintext."""
    stmt_key = select(SystemSetting).where(SystemSetting.key == "SECRET_ROOM_KEY")
    res_key = await db.execute(stmt_key)
    setting_key = res_key.scalar_one_or_none()

    is_custom = setting_key is not None and bool(setting_key.value_json)
    return {
        "is_custom": is_custom,
        "updated_at": setting_key.updated_at if setting_key else None,
        "updated_by": setting_key.updated_by if setting_key else "Standart tizim kaliti"
    }



