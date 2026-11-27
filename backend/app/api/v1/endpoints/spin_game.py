import time
import json
import random
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy import select, update, or_, cast, Date
from sqlalchemy.ext.asyncio import AsyncSession

_MAINTENANCE_CACHE = {"is_enabled": False, "message": "", "expires_at": 0}

from app.db.session import get_db
from app.models.spin_reward import SpinRewardSecret, SpinRewardDecoy
from app.models.system_setting import SystemSetting
from app.models.user import User
from app.models.user_spin_inventory import UserSpinInventory
from app.core.security import get_current_user, check_rate_limit
from app.services.spin_service import (
    seed_spin_system,
    get_time_until_tashkent_midnight,
    get_tashkent_now,
    generate_sector_short_name
)

router = APIRouter()


@router.get("/config")
@router.get("/wheel")
async def get_public_spin_wheel_config(
    db: AsyncSession = Depends(get_db)
):
    """
    Public wheel configuration for TMA client app.
    Returns 15 active wheel sectors configured by admins in real-time,
    along with time remaining until next 00:00 daily rotation.
    """
    stmt = select(SpinRewardDecoy).order_by(SpinRewardDecoy.slot_index.asc())
    res = await db.execute(stmt)
    sectors = res.scalars().all()

    if len(sectors) < 15:
        await seed_spin_system(db)
        res = await db.execute(stmt)
        sectors = res.scalars().all()

    time_info = get_time_until_tashkent_midnight()

    return {
        "success": True,
        "countdown": time_info["formatted"],
        "seconds_remaining": time_info["total_seconds"],
        "sectors_count": len(sectors),
        "sectors": [
            {
                "id": s.id,
                "slot_index": s.slot_index,
                "sector_index": s.slot_index - 1,
                "title": s.title,
                "shortName": generate_sector_short_name(s.title, s.reward_type, s.amount),
                "reward_type": s.reward_type,
                "amount": s.amount,
                "tier": getattr(s, "tier", "normal") or ("high" if s.slot_index in [3, 6, 9, 12, 15] else "normal"),
                "icon": s.icon_name or "gift",
                "color": s.color_hex or "#00f0ff",
                "fake_percentage": s.fake_percentage
            }
            for s in sectors
        ]
    }


@router.get("/status")
async def get_user_spin_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Returns player's live spin balance:
    - free_spins_left (out of 3)
    - bonus_spins (earned from tasks or rewards)
    - total_spins_available
    - daily_spins_count
    - countdown until next 00:00 midnight reset
    """
    now_tashkent = get_tashkent_now()
    now_date = now_tashkent.date()
    naive_tashkent = now_tashkent.replace(tzinfo=None)

    # Midnight reset check
    if current_user.daily_spins_reset_at is None or current_user.daily_spins_reset_at.date() < now_date:
        current_user.daily_spins_count = 0
        current_user.daily_spins_reset_at = naive_tashkent
        await db.commit()

    DAILY_FREE_SPINS = 3
    used = current_user.daily_spins_count or 0
    free_left = max(0, DAILY_FREE_SPINS - used)
    bonus = current_user.bonus_spins or 0
    time_info = get_time_until_tashkent_midnight()

    return {
        "success": True,
        "daily_free_limit": DAILY_FREE_SPINS,
        "daily_spins_used": used,
        "free_spins_left": free_left,
        "bonus_spins": bonus,
        "total_spins_available": free_left + bonus,
        "countdown": time_info["formatted"],
        "seconds_remaining": time_info["total_seconds"]
    }


@router.get("/my-rewards")
async def get_my_spin_rewards(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get persistent items won from Omad Barabani by the authenticated player:
    - UC vouchers (pending or delivered via PUBG ID)
    - VIP match tickets, crate coupons, ELO boosters, special drops
    """
    stmt = (
        select(UserSpinInventory)
        .where(UserSpinInventory.user_id == current_user.id)
        .order_by(UserSpinInventory.created_at.desc())
    )
    res = await db.execute(stmt)
    items = res.scalars().all()

    return {
        "success": True,
        "count": len(items),
        "pubg_id": current_user.pubg_id,
        "has_pubg_id": bool(current_user.pubg_id and current_user.pubg_id.strip()),
        "items": [
            {
                "id": item.id,
                "reward_type": item.reward_type,
                "title": item.title,
                "amount": item.amount,
                "status": item.status,
                "voucher_code": item.voucher_code,
                "notes": item.notes,
                "admin_notes": item.admin_notes,
                "icon_name": item.icon_name,
                "color_hex": item.color_hex,
                "delivered_at": item.delivered_at.isoformat() if item.delivered_at else None,
                "created_at": item.created_at.isoformat() if item.created_at else None,
            }
            for item in items
        ]
    }


@router.post("/use-item/{item_id}")
async def use_spin_inventory_item(
    item_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Open or redeem an available inventory item:
    - Crate/Airdrop: Unpacks and credits bonus spins & FX coins!
    - Ticket/VIP: Redeems for +800 FXC!
    - Booster: Explains that it applies automatically on next 1v1 match victory!
    - UC: Delivered by admin via Midasbuy
    """
    stmt = (
        select(UserSpinInventory)
        .where(
            UserSpinInventory.id == item_id,
            UserSpinInventory.user_id == current_user.id
        )
        .with_for_update()
    )
    res = await db.execute(stmt)
    item = res.scalar_one_or_none()

    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Sovrin topilmadi yoki sizning hisobingizga tegishli emas"
        )

    if item.status in ["used", "delivered", "rejected"]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Ushbu sovrin allaqachon ishlatilgan yoki bekor qilingan (holati: {item.status})!"
        )

    r_type = (item.reward_type or "").lower().strip()

    # Lock user row for crediting
    u_stmt = select(User).where(User.id == current_user.id).with_for_update()
    u_res = await db.execute(u_stmt)
    user = u_res.scalar_one_or_none() or current_user

    if r_type == "uc":
        pubg_msg = f"PUBG ID raqamingiz ({user.pubg_id})" if user.pubg_id else "PUBG ID raqamingiz"
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"UC sovg'alari {pubg_msg} orqali Midasbuy tizimidan moderatorlar tomonidan yuboriladi. Holat: Ko'rib chiqilmoqda."
        )

    coins_reward = 0
    spins_reward = 0
    picks_reward = 0
    energy_refilled = False
    message = ""

    if r_type in ["energy_refill", "energy", "booster"]:
        user.energy = 3000
        energy_refilled = True
        item.status = "used"
        item.notes = "Quvvat to'liq tiklandi: 3000/3000 Energiya"
        item.updated_at = datetime.utcnow()
        message = f"⚡ {item.title} ishlatildi! Quvvatingiz to'liq 3000 ga tiklandi!"

    elif r_type in ["coins", "coin"]:
        coins_reward = int(item.amount if item.amount and item.amount > 0 else 100)
        user.coins = (user.coins or 0) + coins_reward
        user.lifetime_coins = (user.lifetime_coins or 0) + coins_reward
        item.status = "used"
        item.notes = f"Tangalar qo'shildi: +{coins_reward} FXC"
        item.updated_at = datetime.utcnow()
        message = f"🪙 {item.title} ishlatildi! Hisobingizga +{coins_reward} FXC qo'shildi!"

    elif r_type in ["spin", "spins"]:
        spins_reward = int(item.amount if item.amount and item.amount > 0 else 1)
        user.bonus_spins = (user.bonus_spins or 0) + spins_reward
        item.status = "used"
        item.notes = f"Bonus spinlar qo'shildi: +{spins_reward} Urinish"
        item.updated_at = datetime.utcnow()
        message = f"🎰 {item.title} ishlatildi! Hisobingizga +{spins_reward} ta bepul aylantirish qo'shildi!"

    elif r_type in ["card_pick", "pick", "card"]:
        picks_reward = int(item.amount or 1)
        setting_key = f"user_cards_{user.telegram_id}"
        stmt_card = select(SystemSetting).where(SystemSetting.key == setting_key).with_for_update()
        res_card = await db.execute(stmt_card)
        setting_card = res_card.scalar_one_or_none()

        card_state = {}
        if setting_card and setting_card.value_json:
            try:
                card_state = json.loads(setting_card.value_json)
                if not isinstance(card_state, dict):
                    card_state = {}
            except Exception:
                card_state = {}

        current_picks = card_state.get("card_picks_available", 0)
        card_state["card_picks_available"] = current_picks + picks_reward

        if setting_card:
            setting_card.value_json = json.dumps(card_state, ensure_ascii=False)
            setting_card.updated_at = datetime.utcnow()
        else:
            setting_card = SystemSetting(
                key=setting_key,
                value_json=json.dumps(card_state, ensure_ascii=False),
                updated_by=str(user.telegram_id),
                updated_at=datetime.utcnow()
            )
            db.add(setting_card)

        item.status = "used"
        item.notes = f"Karta ochish imkoni qo'shildi: +{picks_reward} Pick"
        item.updated_at = datetime.utcnow()
        message = f"🎴 {item.title} ishlatildi! Hisobingizga +{picks_reward} ta karta ochish imkoniyati qo'shildi!"

    elif r_type in ["crate", "item", "airdrop"]:
        coins_reward = int(item.amount * 500) if item.amount and item.amount > 0 else 500
        spins_reward = 2
        user.coins = (user.coins or 0) + coins_reward
        user.lifetime_coins = (user.lifetime_coins or 0) + coins_reward
        user.bonus_spins = (user.bonus_spins or 0) + spins_reward
        item.status = "used"
        item.notes = f"Sandiq ochildi: +{coins_reward} FXC, +{spins_reward} Spin"
        item.updated_at = datetime.utcnow()
        message = f"🎁 {item.title} ochildi! Hisobingizga +{coins_reward} FXC va +{spins_reward} bonus spin qo'shildi!"

    elif r_type in ["ticket", "vip", "coupon"]:
        coins_reward = int(item.amount * 800) if item.amount and item.amount > 0 else 800
        user.coins = (user.coins or 0) + coins_reward
        user.lifetime_coins = (user.lifetime_coins or 0) + coins_reward
        item.status = "used"
        item.notes = f"Kupon almashtirildi: +{coins_reward} FXC"
        item.updated_at = datetime.utcnow()
        message = f"🎟️ {item.title} ishlatildi! Hisobingizga +{coins_reward} FXC qo'shildi!"

    else:
        coins_reward = 300
        user.coins = (user.coins or 0) + coins_reward
        user.lifetime_coins = (user.lifetime_coins or 0) + coins_reward
        item.status = "used"
        item.notes = f"Ishlatildi: +{coins_reward} FXC"
        item.updated_at = datetime.utcnow()
        message = f"Sovrin ishlatildi: +{coins_reward} FXC"

    await db.commit()

    return {
        "success": True,
        "message": message,
        "item_id": item.id,
        "status": item.status,
        "reward_coins": coins_reward,
        "reward_spins": spins_reward,
        "reward_picks": picks_reward,
        "energy_refilled": energy_refilled,
        "user_coins": user.coins,
        "user_energy": user.energy,
        "user_bonus_spins": user.bonus_spins
    }


@router.post("/play")
async def play_spin(
    telegram_id: Optional[int] = Query(None, description="Player's Telegram ID"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    _rate_limit: bool = Depends(check_rate_limit(max_requests=15, window_seconds=60))
):
    """
    Execute Spin Wheel calculation using the True Secret Probability Matrix.
    Completely server-side authoritative RNG.
    Enforces daily drop caps, atomic spin deduction, and maintenance kill-switch.
    """
    if telegram_id is not None and telegram_id != current_user.telegram_id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Boshqa o'yinchi hisobidan barabanni aylantirish taqiqlangan"
        )

    # 1. Lock user row and evaluate spin balance
    u_stmt = select(User).where(User.id == current_user.id).with_for_update()
    u_res = await db.execute(u_stmt)
    user = u_res.scalar_one_or_none() or current_user

    if user.is_banned:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Akkauntingiz bloklangan"
        )

    now_tashkent = get_tashkent_now()
    now_date = now_tashkent.date()
    naive_tashkent = now_tashkent.replace(tzinfo=None)

    # Daily free spin counter reset at Tashkent 00:00 midnight
    if user.daily_spins_reset_at is None or user.daily_spins_reset_at.date() < now_date:
        user.daily_spins_count = 0
        user.daily_spins_reset_at = naive_tashkent

    DAILY_FREE_SPINS = 3
    free_spins_available = max(0, DAILY_FREE_SPINS - (user.daily_spins_count or 0))
    bonus_spins_available = user.bonus_spins or 0

    if free_spins_available <= 0 and bonus_spins_available <= 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Bugungi bepul aylantirishlar (3/3) tugagan va hisobingizda bonus spinlar mavjud emas!"
        )

    # Atomically consume 1 spin
    if free_spins_available > 0:
        user.daily_spins_count = (user.daily_spins_count or 0) + 1
        free_spins_available -= 1
    else:
        user.bonus_spins = max(0, bonus_spins_available - 1)

    # 2. Check maintenance mode (cached for 20 seconds to minimize remote DB latency)
    now_ts = time.time()
    if now_ts > _MAINTENANCE_CACHE["expires_at"]:
        m_stmt = select(SystemSetting).where(SystemSetting.key == "maintenance_mode")
        m_res = await db.execute(m_stmt)
        m_st = m_res.scalar_one_or_none()
        if m_st and m_st.value_json:
            try:
                m_data = json.loads(m_st.value_json)
                _MAINTENANCE_CACHE["is_enabled"] = bool(m_data.get("is_enabled"))
                _MAINTENANCE_CACHE["message"] = m_data.get("message", "Omad barabani vaqtincha to'xtatilgan")
            except Exception:
                _MAINTENANCE_CACHE["is_enabled"] = False
        else:
            _MAINTENANCE_CACHE["is_enabled"] = False
        _MAINTENANCE_CACHE["expires_at"] = now_ts + 60.0

    if _MAINTENANCE_CACHE["is_enabled"]:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=_MAINTENANCE_CACHE["message"]
        )

    # 3. Multi-tier drop resets (Atomic single-query bulk resets for high speed)
    now_iso = now_tashkent.isocalendar()  # (year, week_num, weekday)
    now_week = (now_iso[0], now_iso[1])
    now_month = (now_tashkent.year, now_tashkent.month)
    naive_tashkent = now_tashkent.replace(tzinfo=None)

    # Perform atomic bulk reset in 1 single fast SQL query if midnight has passed
    await db.execute(
        update(SpinRewardSecret)
        .where(
            or_(
                SpinRewardSecret.last_drop_reset_at.is_(None),
                cast(SpinRewardSecret.last_drop_reset_at, Date) < now_date
            )
        )
        .values(
            current_day_drops=0,
            last_drop_reset_at=naive_tashkent
        )
    )

    # 4. Fetch True Secret Matrix (Clean, already reset, fast non-locking read)
    stmt = (
        select(SpinRewardSecret)
        .where(SpinRewardSecret.is_active == True)
        .order_by(SpinRewardSecret.slot_index.asc())
    )
    res = await db.execute(stmt)
    rewards = res.scalars().all()

    if not rewards:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Baraban sovg'alari topilmadi")

    # 4. Strict True RNG Candidate Pool (Zero-probability and Zero-limit items STRICTLY excluded)
    # A reward with probability_weight <= 0.0 or any limit set to 0 can NEVER be selected under any circumstances.
    positive_rewards = [r for r in rewards if r.is_active and r.probability_weight > 0.0]
    if not positive_rewards:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Omad barabanida faol sovg'alar mavjud emas (barcha sovg'alar ehtimolligi 0 qilingan)"
        )

    def is_reward_eligible(r) -> bool:
        # Zero limit means strictly 0 drops allowed (blocked completely)
        if r.daily_max_drop == 0:
            return False
        if getattr(r, "weekly_max_drop", -1) == 0:
            return False
        if getattr(r, "monthly_max_drop", -1) == 0:
            return False

        # Positive limit caps
        if r.daily_max_drop > 0 and (r.current_day_drops or 0) >= r.daily_max_drop:
            return False
        w_limit = getattr(r, "weekly_max_drop", -1)
        if w_limit > 0 and (getattr(r, "current_week_drops", 0) or 0) >= w_limit:
            return False
        m_limit = getattr(r, "monthly_max_drop", -1)
        if m_limit > 0 and (getattr(r, "current_month_drops", 0) or 0) >= m_limit:
            return False

        return True

    eligible_rewards = [r for r in positive_rewards if is_reward_eligible(r)]

    # Fallback to infinite positive rewards if all eligible rewards reached their cap
    if not eligible_rewards:
        infinite_pool = [
            r for r in positive_rewards
            if (r.daily_max_drop == -1 or r.daily_max_drop is None) and
               getattr(r, "weekly_max_drop", -1) in (-1, None) and
               getattr(r, "monthly_max_drop", -1) in (-1, None)
        ]
        eligible_rewards = infinite_pool if infinite_pool else [
            r for r in positive_rewards
            if r.daily_max_drop != 0 and getattr(r, "weekly_max_drop", -1) != 0 and getattr(r, "monthly_max_drop", -1) != 0
        ]

    if not eligible_rewards:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Omad barabanida barcha sovg'alar kunlik/haftalik/oylik limitiga yetgan"
        )

    # 5. Weighted Random Selection (True RNG - Guaranteed Zero-Drop Block)
    weights = [float(r.probability_weight) for r in eligible_rewards]
    selected_reward = random.choices(eligible_rewards, weights=weights, k=1)[0]

    # 6. Increment all 3 drop counters and record timestamps
    selected_reward.current_day_drops = (selected_reward.current_day_drops or 0) + 1
    selected_reward.current_week_drops = (getattr(selected_reward, "current_week_drops", 0) or 0) + 1
    selected_reward.current_month_drops = (getattr(selected_reward, "current_month_drops", 0) or 0) + 1
    selected_reward.last_drop_reset_at = naive_tashkent
    selected_reward.last_week_reset_at = naive_tashkent
    selected_reward.last_month_reset_at = naive_tashkent

    # 7. Authoritatively credit reward to player account
    inventory_record = None
    r_type = (selected_reward.reward_type or "").lower().strip()

    if r_type in ["coins", "coin"] and selected_reward.amount > 0:
        c_amt = int(selected_reward.amount)
        user.coins = (user.coins or 0) + c_amt
        user.lifetime_coins = (user.lifetime_coins or 0) + c_amt
    elif r_type in ["energy_refill", "energy"]:
        user.energy = 3000
    elif r_type in ["spin", "spins"] and selected_reward.amount > 0:
        user.bonus_spins = (user.bonus_spins or 0) + int(selected_reward.amount)
    elif r_type in ["card_pick", "pick", "card"]:
        import secrets
        picks_amt = int(selected_reward.amount if selected_reward.amount > 0 else 1)
        setting_key = f"user_cards_{user.telegram_id}"
        stmt_card = select(SystemSetting).where(SystemSetting.key == setting_key).with_for_update()
        res_card = await db.execute(stmt_card)
        setting_card = res_card.scalar_one_or_none()

        card_state = {}
        if setting_card and setting_card.value_json:
            try:
                card_state = json.loads(setting_card.value_json)
                if not isinstance(card_state, dict):
                    card_state = {}
            except Exception:
                card_state = {}

        current_picks = int(card_state.get("card_picks_available") or 0)
        card_state["card_picks_available"] = current_picks + picks_amt

        if setting_card:
            setting_card.value_json = json.dumps(card_state, ensure_ascii=False)
            setting_card.updated_at = datetime.utcnow()
        else:
            setting_card = SystemSetting(
                key=setting_key,
                value_json=json.dumps(card_state, ensure_ascii=False),
                updated_by=str(user.telegram_id),
                updated_at=datetime.utcnow()
            )
            db.add(setting_card)

        v_code = f"FX-CARD{picks_amt}-{secrets.token_hex(3).upper()}"
        inventory_record = UserSpinInventory(
            user_id=user.id,
            telegram_id=user.telegram_id,
            reward_type="card_pick",
            title=selected_reward.title,
            amount=picks_amt,
            status="used",
            voucher_code=v_code,
            notes=f"25-talik Mystery Grid ga avtomatik qo'shildi: +{picks_amt} Pick",
            icon_name=selected_reward.icon_name,
            color_hex=selected_reward.color_hex,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        db.add(inventory_record)

    elif r_type in ["uc", "ticket", "vip", "booster", "item", "crate", "airdrop"]:
        import secrets
        type_prefix = r_type.upper()
        amt_suffix = int(selected_reward.amount) if selected_reward.amount > 0 else 1
        rand_token = secrets.token_hex(3).upper()
        v_code = f"FX-{type_prefix}{amt_suffix}-{rand_token}"

        if r_type == "uc":
            initial_status = "pending"
            pubg_str = f"PUBG ID: {user.pubg_id}" if user.pubg_id else "PUBG ID: Kiritilmagan (Profil sozlamalaridan kiriting)"
            notes_str = f"{pubg_str} | IGN: {user.in_game_name or user.username or 'Nomalum'}"
        elif r_type in ["ticket", "vip"]:
            initial_status = "available"
            notes_str = f"Maxsus sandiq/turnir chiptasi: {selected_reward.title}"
        else:
            initial_status = "available"
            notes_str = f"Sovg'a: {selected_reward.title}"

        inventory_record = UserSpinInventory(
            user_id=user.id,
            telegram_id=user.telegram_id,
            reward_type=r_type,
            title=selected_reward.title,
            amount=selected_reward.amount if selected_reward.amount > 0 else 1.0,
            status=initial_status,
            voucher_code=v_code,
            notes=notes_str,
            icon_name=selected_reward.icon_name,
            color_hex=selected_reward.color_hex,
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow()
        )
        db.add(inventory_record)

    if inventory_record:
        await db.flush()

    await db.commit()

    free_left = max(0, DAILY_FREE_SPINS - (user.daily_spins_count or 0))
    bonus_left = user.bonus_spins or 0

    return {
        "success": True,
        "slot_index": selected_reward.slot_index,
        "sector_index": selected_reward.slot_index - 1,  # 0-indexed for frontend wheel
        "daily_free_limit": DAILY_FREE_SPINS,
        "free_spins_left": free_left,
        "bonus_spins": bonus_left,
        "total_spins_available": free_left + bonus_left,
        "inventory_item": {
            "id": inventory_record.id,
            "reward_type": inventory_record.reward_type,
            "title": inventory_record.title,
            "amount": inventory_record.amount,
            "status": inventory_record.status,
            "voucher_code": inventory_record.voucher_code,
            "notes": inventory_record.notes
        } if inventory_record else None,
        "reward": {
            "id": selected_reward.id,
            "title": selected_reward.title,
            "type": selected_reward.reward_type,
            "amount": selected_reward.amount,
            "tier": getattr(selected_reward, "tier", "normal") or "normal",
            "icon": selected_reward.icon_name,
            "color": selected_reward.color_hex
        }
    }
