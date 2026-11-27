import json
from datetime import datetime
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.user import User
from app.models.admin_user import AdminUser
from app.models.system_setting import SystemSetting
from app.core.security import (
    get_current_user,
    get_current_admin,
    require_permission,
    log_admin_action,
    check_rate_limit,
    check_maintenance_mode,
)

router = APIRouter()

MAX_ENERGY = 3000
RECHARGE_RATE_PER_SEC = round(3000 / 21600, 4)  # ~0.1389/s (1 energy per 7.2s, exactly 3000 in 6 hours)
DAILY_TAP_CAP = 12000
MAX_DAILY_REFILLS = 2


class TapBatchRequest(BaseModel):
    taps: int = Field(..., ge=1, le=100, description="Number of taps in this batch (1-100)")
    client_timestamp: int | None = None


class CoinSyncRequest(BaseModel):
    coins: Optional[int] = Field(default=None, description="Optional client balance for telemetry")
    client_timestamp: int | None = None
    reason: str | None = "client_sync"


class CoinAddRequest(BaseModel):
    amount: int = Field(..., ge=1, description="Coins amount to credit to user")
    reason: str | None = "admin_grant"


class CoinStateResponse(BaseModel):
    coins: int
    energy: int
    max_energy: int = MAX_ENERGY
    recharge_rate: float = RECHARGE_RATE_PER_SEC
    daily_taps_count: int
    daily_cap: int = DAILY_TAP_CAP
    daily_refills_left: int
    server_time: str


def _update_energy_and_daily_resets(user: User, now: datetime) -> None:
    """Helper to recalculate energy regeneration and reset daily counters at midnight."""
    # 1. Daily midnight reset
    if user.daily_taps_reset_at is None or user.daily_taps_reset_at.date() < now.date():
        user.daily_taps_count = 0
        user.daily_refills_used = 0
        user.daily_taps_reset_at = now

    # 2. Passive energy regeneration (+3 per second up to MAX_ENERGY)
    if user.energy < MAX_ENERGY:
        last_time = user.last_energy_updated_at or now
        elapsed_seconds = (now - last_time).total_seconds()
        if elapsed_seconds > 0:
            recovered = int(elapsed_seconds * RECHARGE_RATE_PER_SEC)
            if recovered > 0:
                user.energy = min(MAX_ENERGY, user.energy + recovered)
                user.last_energy_updated_at = now
    else:
        user.last_energy_updated_at = now


@router.get("/state", response_model=CoinStateResponse)
@router.get("/state/{telegram_id}", response_model=CoinStateResponse)
async def get_coin_state(
    telegram_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get current coin balance, energy status, and daily limits.
    Protected: Users can only view their own state (unless admin).
    """
    target_user = current_user
    if telegram_id is not None and telegram_id != current_user.telegram_id:
        if current_user.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Boshqa foydalanuvchi tanga ma'lumotlarini ko'rish taqiqlangan"
            )
        res = await db.execute(select(User).where(User.telegram_id == telegram_id))
        target_user = res.scalar_one_or_none()
        if not target_user:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Foydalanuvchi topilmadi"
            )

    now = datetime.utcnow()
    _update_energy_and_daily_resets(target_user, now)
    await db.commit()

    return CoinStateResponse(
        coins=target_user.coins,
        energy=target_user.energy,
        max_energy=MAX_ENERGY,
        recharge_rate=RECHARGE_RATE_PER_SEC,
        daily_taps_count=target_user.daily_taps_count,
        daily_cap=DAILY_TAP_CAP,
        daily_refills_left=max(0, MAX_DAILY_REFILLS - target_user.daily_refills_used),
        server_time=now.isoformat()
    )


@router.post("/tap-batch")
@router.post("/tap-batch/{telegram_id}")
async def submit_tap_batch(
    payload: TapBatchRequest,
    telegram_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    _rate_limit: bool = Depends(check_rate_limit(max_requests=120, window_seconds=60))
):
    """
    Process debounced batch of taps securely with anti-cheat.
    Row-level locking (with_for_update) prevents race conditions.
    """
    if telegram_id is not None and telegram_id != current_user.telegram_id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Boshqa foydalanuvchi hisobiga bosish taqiqlangan"
        )

    await check_maintenance_mode(db)

    # Concurrency safe: lock row during tap evaluation
    stmt = select(User).where(User.id == current_user.id).with_for_update()
    res = await db.execute(stmt)
    user = res.scalar_one_or_none()

    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Foydalanuvchi topilmadi")

    if user.is_banned:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Akkauntingiz bloklangan")

    now = datetime.utcnow()
    _update_energy_and_daily_resets(user, now)

    available_daily = max(0, DAILY_TAP_CAP - user.daily_taps_count)
    if available_daily <= 0:
        return {
            "success": False,
            "message": "Kunlik bosish limiti tugadi. Ertaga 00:00 da yangilanadi.",
            "added_coins": 0,
            "coins": user.coins,
            "energy": user.energy,
            "daily_taps_count": user.daily_taps_count
        }

    # Grant only what energy and daily cap authoritatively allow
    actual_taps = min(payload.taps, user.energy, available_daily)
    if actual_taps <= 0:
        return {
            "success": False,
            "message": "Energiya tugagan. Qayta tiklanishini kuting.",
            "added_coins": 0,
            "coins": user.coins,
            "energy": user.energy,
            "daily_taps_count": user.daily_taps_count
        }

    old_coins = user.coins
    user.coins += actual_taps
    user.lifetime_coins = (user.lifetime_coins or 0) + actual_taps
    user.energy -= actual_taps
    user.daily_taps_count += actual_taps
    user.last_energy_updated_at = now

    # Milestone check: Every 1,000 coins earned gives 1 card pick without deducting coins!
    new_milestone_picks = (user.coins // 1000) - (old_coins // 1000)
    if new_milestone_picks > 0 and user.telegram_id:
        try:
            cards_key = f"user_cards_{user.telegram_id}"
            stmt_cards = select(SystemSetting).where(SystemSetting.key == cards_key).with_for_update()
            cards_setting = (await db.execute(stmt_cards)).scalar_one_or_none()
            if cards_setting and cards_setting.value_json:
                cards_data = json.loads(cards_setting.value_json)
                if isinstance(cards_data, dict):
                    cards_data["card_picks_available"] = int(cards_data.get("card_picks_available") or 0) + new_milestone_picks
                    cards_data["lifetime_coins_milestone"] = user.coins
                    cards_data["card_tap_countdown"] = 1000 - (user.coins % 1000) if (user.coins % 1000) != 0 else 1000
                    cards_setting.value_json = json.dumps(cards_data, ensure_ascii=False)
                    cards_setting.updated_at = now
                    db.add(cards_setting)
        except Exception:
            pass

    await db.commit()

    return {
        "success": True,
        "added_coins": actual_taps,
        "coins": user.coins,
        "energy": user.energy,
        "daily_taps_count": user.daily_taps_count,
        "daily_refills_left": max(0, MAX_DAILY_REFILLS - user.daily_refills_used)
    }


@router.post("/refill")
@router.post("/refill/{telegram_id}")
async def use_energy_refill(
    telegram_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Instantly refill user's energy to 1000 using one of daily 3 free boosters.
    Server-authoritative check on daily refills.
    """
    if telegram_id is not None and telegram_id != current_user.telegram_id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Boshqa foydalanuvchi quvvatini to'ldirish taqiqlangan"
        )

    stmt = select(User).where(User.id == current_user.id).with_for_update()
    res = await db.execute(stmt)
    user = res.scalar_one_or_none()

    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Foydalanuvchi topilmadi")

    now = datetime.utcnow()
    _update_energy_and_daily_resets(user, now)

    if user.daily_refills_used >= MAX_DAILY_REFILLS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bugungi bepul to'liq quvvat limitlari (3/3) tugagan!"
        )

    user.energy = MAX_ENERGY
    user.daily_refills_used += 1
    user.last_energy_updated_at = now

    await db.commit()

    return {
        "success": True,
        "message": "Energiya 100% to'ldirildi!",
        "energy": user.energy,
        "daily_refills_left": max(0, MAX_DAILY_REFILLS - user.daily_refills_used)
    }


@router.post("/sync")
@router.post("/sync/{telegram_id}")
async def sync_user_coins(
    payload: CoinSyncRequest,
    telegram_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Server-authoritative coin reconciliation:
    Never trusts client coin totals. Reconciles energy and returns true server balance.
    """
    now = datetime.utcnow()
    _update_energy_and_daily_resets(current_user, now)
    await db.commit()

    return {
        "success": True,
        "coins": current_user.coins,
        "energy": current_user.energy,
        "message": "Tangalar hisobi server bilan muvaffaqiyatli sinxronlashtirildi"
    }


@router.post("/add/{telegram_id}")
async def add_user_coins_reward(
    telegram_id: int,
    payload: CoinAddRequest,
    admin: AdminUser = Depends(require_permission("can_manage_coins")),
    db: AsyncSession = Depends(get_db)
):
    """
    Credit bonus coins to user.
    Strictly restricted to Admin users with full audit logging.
    """
    result = await db.execute(select(User).where(User.telegram_id == telegram_id))
    user = result.scalar_one_or_none()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Foydalanuvchi topilmadi"
        )

    user.coins = (user.coins or 0) + payload.amount
    user.lifetime_coins = (user.lifetime_coins or 0) + payload.amount
    user.updated_at = datetime.utcnow()
    await db.commit()

    await log_admin_action(
        db=db,
        action="add_coins",
        target=f"user_{telegram_id}",
        details={"amount": payload.amount, "reason": payload.reason},
        admin_id=admin.id,
        admin_name=admin.username
    )

    return {
        "success": True,
        "added": payload.amount,
        "coins": user.coins,
        "message": f"+{payload.amount} FX Coins hisobga qo'shildi"
    }
