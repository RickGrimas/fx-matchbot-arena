import json
import os
import secrets
import time
from datetime import datetime, timedelta, timezone
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Request, UploadFile, File, Query
from sqlalchemy import select, func, update, delete, desc, text
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.core.security import (
    hash_password,
    generate_compliant_password,
    get_current_admin,
    require_permission,
    require_super_admin,
    log_admin_action
)
from app.models.admin_user import AdminUser, AdminPermission, AdminAuditLog
from app.models.ai_log import AILog
from app.models.system_setting import SystemSetting
from app.models.user import User
from app.models.user_task import UserTask
from app.models.task import Task
from app.schemas.admin import (
    SlideshowUpdateRequest,
    SystemRulesUpdateRequest,
    OnboardingSettingsUpdateRequest,
    SubAdminCreateRequest,
    SubAdminUpdateRequest,
    SubAdminResponse
)
from app.services.bot_menu_service import bot_menu_service
from app.services.mandatory_subscription_service import mandatory_sub_service

router = APIRouter()

SERVER_BOOT_TIME = time.time()

# In-memory cache for HQ telemetry stats to avoid 20+ cross-continent DB round-trips
_STATS_CACHE: Dict[str, Any] = {
    "data": None,
    "timestamp": 0.0,
    "ttl": 8.0  # 8-second caching window
}


def format_uptime(seconds: int) -> str:
    """Format uptime in human readable Uzbek format."""
    days = seconds // 86400
    hours = (seconds % 86400) // 3600
    minutes = (seconds % 3600) // 60
    secs = seconds % 60
    if days > 0:
        return f"{days} kun {hours} soat {minutes} daq"
    elif hours > 0:
        return f"{hours} soat {minutes} daq"
    elif minutes > 0:
        return f"{minutes} daq {secs} sek"
    else:
        return f"{secs} sek"


# --- 1. Dashboard Live Telemetry Stats ---
@router.get("/stats")
async def get_dashboard_stats(
    force_refresh: bool = False,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin)
):
    """Retrieve comprehensive HQ live telemetry: queues, active duels, users, demography, activity feed."""
    now_ts = time.time()
    if not force_refresh and _STATS_CACHE["data"] and (now_ts - _STATS_CACHE["timestamp"] < _STATS_CACHE["ttl"]):
        cached_result = dict(_STATS_CACHE["data"])
        cached_result["cached"] = True
        cached_result["uptime_seconds"] = int(now_ts - SERVER_BOOT_TIME)
        cached_result["uptime_formatted"] = format_uptime(cached_result["uptime_seconds"])
        return cached_result

    t0 = time.perf_counter()
    await db.execute(text("SELECT 1"))
    db_latency_ms = round((time.perf_counter() - t0) * 1000, 1)

    now_utc = datetime.now(timezone.utc)
    now_naive = now_utc.replace(tzinfo=None)
    today_midnight = datetime(now_utc.year, now_utc.month, now_utc.day)
    fifteen_min_ago = now_naive - timedelta(minutes=15)
    one_day_ago = now_naive - timedelta(hours=24)

    # 1. Single aggregated user stats query to eliminate 8 sequential cross-continent DB round-trips
    user_stats_stmt = select(
        func.count(User.id).label("total_users"),
        func.count(User.id).filter(User.pubg_id.isnot(None)).label("verified_users"),
        func.count(User.id).filter(User.is_banned == True).label("banned_users"),
        func.count(User.id).filter(User.updated_at >= one_day_ago).label("active_today"),
        func.count(User.id).filter(User.updated_at >= fifteen_min_ago).label("active_15m"),
        func.count(User.id).filter(User.created_at >= today_midnight).label("today_registered"),
        func.coalesce(func.sum(User.coins), 0).label("total_coins"),
        func.coalesce(func.sum(User.bonus_spins), 0).label("total_spins"),
    )
    user_row = (await db.execute(user_stats_stmt)).one()
    total_users = user_row.total_users or 0
    verified_users = user_row.verified_users or 0
    banned_users = user_row.banned_users or 0
    active_today = user_row.active_today or 0
    active_15m = user_row.active_15m or 0
    today_registered = user_row.today_registered or 0
    total_coins = user_row.total_coins or 0
    total_spins = user_row.total_spins or 0
    avg_elo = 0.0

    # 2. Combined SystemSettings query for VIP and Cards to eliminate round-trip overhead
    settings_res = await db.execute(
        select(SystemSetting.key, SystemSetting.value_json).where(
            (SystemSetting.key.like("user_vip_%")) | (SystemSetting.key.like("user_cards_%"))
        )
    )
    vip_count = 0
    total_cards_unlocked = 0
    gold_cards_found = 0
    for key, row in settings_res.all():
        try:
            val = json.loads(row) if isinstance(row, str) else row
            if key.startswith("user_vip_") and val.get("is_vip") is True:
                vip_count += 1
            elif key.startswith("user_cards_"):
                unlocked = val.get("unlocked_card_ids") or []
                total_cards_unlocked += len(unlocked)
                if 20 in unlocked:
                    gold_cards_found += 1
        except Exception:
            pass

    # 2. Match engine breakdown (zeros as matches are decommissioned)
    total_matches = 0
    today_matches = 0
    in_queue = 0
    in_lobby = 0
    in_progress = 0
    in_verifying = 0
    disputed_matches = 0
    completed_matches = 0
    cancelled_matches = 0
    active_matches = 0

    # 3. Tasks & Missions pending verifications
    pending_tasks = await db.scalar(
        select(func.count(UserTask.id)).where(UserTask.status.in_(["pending", "pending_review"]))
    ) or 0

    # 4. Sub-admins
    subadmins_count = await db.scalar(
        select(func.count(AdminUser.id)).where(AdminUser.role == "sub_admin", AdminUser.is_active == True)
    ) or 0

    # 4. Regional Server breakdown
    server_res = await db.execute(
        select(User.server, func.count(User.id))
        .where(User.server.isnot(None))
        .group_by(User.server)
    )
    server_stats = {r[0] or "Yevropa": r[1] for r in server_res.all()}

    # 5. Device breakdown
    device_res = await db.execute(
        select(User.device, func.count(User.id))
        .where(User.device.isnot(None))
        .group_by(User.device)
    )
    device_stats = {r[0] or "Telefon": r[1] for r in device_res.all()}

    # 6. Play style breakdown
    style_res = await db.execute(
        select(User.play_style, func.count(User.id))
        .where(User.play_style.isnot(None))
        .group_by(User.play_style)
    )
    play_style_stats = {r[0] or "Assaulter": r[1] for r in style_res.all()}

    # 7. Recent Live Match Activity
    recent_matches = []

    # 8. Recent Registered Users (Latest 5 users)
    recent_users_stmt = select(User).order_by(desc(User.id)).limit(5)
    users_res = await db.execute(recent_users_stmt)
    recent_users = []
    for u in users_res.scalars().all():
        recent_users.append({
            "id": u.id,
            "telegram_id": u.telegram_id,
            "in_game_name": u.in_game_name or u.username or f"ID: {u.telegram_id}",
            "pubg_id": u.pubg_id or "-",
            "server": u.server or "Yevropa",
            "device": u.device or "Telefon",
            "elo_rating": round(float(getattr(u, 'coins', 0) or 0), 1),
            "coins": u.coins or 0,
            "created_at": u.created_at.isoformat() if u.created_at else None
        })

    # 9. Maintenance / Kill-Switch check
    maintenance_setting = await db.scalar(
        select(SystemSetting.value_json).where(SystemSetting.key == "maintenance_mode")
    )
    is_maintenance = False
    if maintenance_setting:
        try:
            val = json.loads(maintenance_setting) if isinstance(maintenance_setting, str) else maintenance_setting
            is_maintenance = bool(val.get("is_enabled", False))
        except Exception:
            pass

    uptime_sec = int(time.time() - SERVER_BOOT_TIME)

    stats_response = {
        "total_users": total_users,
        "verified_users": verified_users,
        "active_today": active_today,
        "active_15m": active_15m,
        "today_registered": today_registered,
        "banned_users": banned_users,
        "vip_count": vip_count,
        "total_coins": total_coins,
        "total_spins": total_spins,
        "avg_elo": avg_elo,
        "total_matches": total_matches,
        "today_matches": today_matches,
        "active_matches": active_matches,
        "in_queue": in_queue,
        "in_lobby": in_lobby,
        "in_progress": in_progress,
        "in_verifying": in_verifying,
        "disputed_matches": disputed_matches,
        "completed_matches": completed_matches,
        "cancelled_matches": cancelled_matches,
        "subadmins_count": subadmins_count,
        "server_stats": server_stats,
        "device_stats": device_stats,
        "play_style_stats": play_style_stats,
        "recent_matches": recent_matches,
        "recent_users": recent_users,
        "db_latency_ms": db_latency_ms,
        "uptime_seconds": uptime_sec,
        "uptime_formatted": format_uptime(uptime_sec),
        "total_cards_unlocked": total_cards_unlocked,
        "gold_cards_found": gold_cards_found,
        "pending_tasks": pending_tasks,
        "sweeper_status": "FAOL (15-daqiqalik auto-guard)",
        "maintenance_mode": is_maintenance,
        "system_status": "OPTIMAL",
        "timestamp": datetime.now(timezone.utc).isoformat()
    }

    _STATS_CACHE["data"] = stats_response
    _STATS_CACHE["timestamp"] = now_ts
    return stats_response


# --- 1B. Dedicated Macro/Micro Analytics Dashboard ---
@router.get("/analytics")
async def get_dashboard_analytics(
    timeframe: str = "all",  # "all", "year", "month", "week", "day"
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(get_current_admin)
):
    """
    Comprehensive System-Wide Analytics Dashboard:
    - Timeframe filtering: all, year, month, week, day
    - Player Inflow, Outflow (churn), DAU, WAU, MAU, Retention
    - Barchart time-series for visual trends (New Users, Active Users, Matches, Coins Volume)
    - Matchmaking and Disputes breakdown
    - FX Coins & Economy velocity
    - Cards & Secret Room vault distribution
    - Technical telemetry & uptime
    """
    t0 = time.perf_counter()
    await db.execute(text("SELECT 1"))
    db_latency_ms = round((time.perf_counter() - t0) * 1000, 1)

    now_utc = datetime.now(timezone.utc)
    now_naive = now_utc.replace(tzinfo=None)

    # 1. Determine timeframe boundaries
    if timeframe == "day":
        start_date = now_naive - timedelta(hours=24)
        prev_start_date = now_naive - timedelta(hours=48)
        timeframe_label = "Kunlik (Oxirgi 24 soat)"
    elif timeframe == "week":
        start_date = now_naive - timedelta(days=7)
        prev_start_date = now_naive - timedelta(days=14)
        timeframe_label = "Haftalik (Oxirgi 7 kun)"
    elif timeframe == "month":
        start_date = now_naive - timedelta(days=30)
        prev_start_date = now_naive - timedelta(days=60)
        timeframe_label = "Oylik (Oxirgi 30 kun)"
    elif timeframe == "year":
        start_date = now_naive - timedelta(days=365)
        prev_start_date = now_naive - timedelta(days=730)
        timeframe_label = "Yillik (Oxirgi 12 oy)"
    else:
        timeframe = "all"
        start_date = None
        prev_start_date = None
        timeframe_label = "Umumiy Barcha Davr"

    # 2. Player Dynamics (Registrations, Growth, Churn, Inactivity)
    total_registered = await db.scalar(select(func.count(User.id))) or 0
    verified_players = await db.scalar(select(func.count(User.id)).where(User.pubg_id.isnot(None))) or 0
    banned_players = await db.scalar(select(func.count(User.id)).where(User.is_banned == True)) or 0

    if start_date:
        new_players = await db.scalar(select(func.count(User.id)).where(User.created_at >= start_date)) or 0
    else:
        new_players = total_registered

    if prev_start_date and start_date:
        new_players_prev = await db.scalar(
            select(func.count(User.id)).where(User.created_at >= prev_start_date, User.created_at < start_date)
        ) or 0
    else:
        new_players_prev = 0

    growth_pct = 0.0
    if new_players_prev > 0:
        growth_pct = round(((new_players - new_players_prev) / new_players_prev) * 100, 1)
    elif new_players > 0:
        growth_pct = 100.0

    # Active / Inactive / Churn
    one_day_ago = now_naive - timedelta(hours=24)
    seven_days_ago = now_naive - timedelta(days=7)
    thirty_days_ago = now_naive - timedelta(days=30)

    dau = await db.scalar(select(func.count(User.id)).where(User.updated_at >= one_day_ago)) or 0
    wau = await db.scalar(select(func.count(User.id)).where(User.updated_at >= seven_days_ago)) or 0
    mau = await db.scalar(select(func.count(User.id)).where(User.updated_at >= thirty_days_ago)) or 0
    active_in_period = await db.scalar(select(func.count(User.id)).where(User.updated_at >= start_date)) if start_date else wau

    # Churn / Inactive (users whose last activity was > 7 days ago or never updated)
    inactive_players = await db.scalar(select(func.count(User.id)).where(User.updated_at < seven_days_ago)) or 0
    churn_rate_pct = round((inactive_players / total_registered * 100), 1) if total_registered > 0 else 0.0
    retention_rate_pct = round((wau / total_registered * 100), 1) if total_registered > 0 else 0.0
    verified_pct = round((verified_players / total_registered * 100), 1) if total_registered > 0 else 0.0

    # VIP users count from SystemSetting
    vip_res = await db.execute(select(SystemSetting.value_json).where(SystemSetting.key.like("user_vip_%")))
    vip_count = 0
    for v_row in vip_res.scalars().all():
        try:
            val = json.loads(v_row) if isinstance(v_row, str) else v_row
            if val.get("is_vip") is True:
                vip_count += 1
        except Exception:
            pass

    # 3. Tasks & Missions Analytics
    total_tasks_count = await db.scalar(select(func.count(Task.id))) or 0
    active_tasks_count = await db.scalar(select(func.count(Task.id)).where(Task.is_active == True)) or 0
    completed_tasks_count = await db.scalar(
        select(func.count(UserTask.id)).where(UserTask.status == "completed")
    ) or 0
    pending_tasks_count = await db.scalar(
        select(func.count(UserTask.id)).where(UserTask.status.in_(["pending", "pending_review"]))
    ) or 0
    tasks_analytics = {
        "total_tasks": total_tasks_count,
        "active_tasks": active_tasks_count,
        "completed_tasks": completed_tasks_count,
        "pending_tasks": pending_tasks_count,
        "completion_rate_pct": round((completed_tasks_count / max(completed_tasks_count + pending_tasks_count, 1)) * 100, 1)
    }

    # Matches telemetry (Decommissioned)
    total_matches = 0
    completed_matches = 0
    disputed_matches = 0
    cancelled_matches = 0
    active_matches_period = 0
    dispute_rate_pct = 0.0
    completion_rate_pct = 0.0

    # 4. Economy & FX Coins
    total_circulating_coins = await db.scalar(select(func.coalesce(func.sum(User.coins), 0))) or 0
    max_coins_player = await db.scalar(select(func.coalesce(func.max(User.coins), 0))) or 0
    avg_coins_per_player = round(total_circulating_coins / total_registered, 1) if total_registered > 0 else 0
    total_spins_pool = await db.scalar(select(func.coalesce(func.sum(User.bonus_spins), 0))) or 0
    daily_taps_volume = await db.scalar(select(func.coalesce(func.sum(User.daily_taps_count), 0))) or 0
    total_energy_pool = await db.scalar(select(func.coalesce(func.sum(User.energy), 0))) or 0
    avg_elo_rating = 0.0

    # 5. Cards & Vault Collection
    cards_res = await db.execute(select(SystemSetting.value_json).where(SystemSetting.key.like("user_cards_%")))
    total_unlocked_cards = 0
    gold_cards_found = 0
    mythic_cards_found = 0
    epic_cards_found = 0
    users_with_cards = 0

    for c_row in cards_res.scalars().all():
        try:
            data = json.loads(c_row) if isinstance(c_row, str) else c_row
            unlocked = data.get("unlocked_card_ids") or []
            if unlocked:
                users_with_cards += 1
                total_unlocked_cards += len(unlocked)
                if 20 in unlocked:
                    gold_cards_found += 1
                if any(cid in unlocked for cid in [17, 18, 19, 21, 22]):
                    mythic_cards_found += 1
                if any(cid in unlocked for cid in [23, 24, 25]):
                    epic_cards_found += 1
        except Exception:
            pass

    avg_cards_per_player = round(total_unlocked_cards / total_registered, 1) if total_registered > 0 else 0.0

    # 6. Demographics
    server_res = await db.execute(
        select(User.server, func.count(User.id)).where(User.server.isnot(None)).group_by(User.server)
    )
    server_distribution = {r[0] or "Yevropa": r[1] for r in server_res.all()}

    device_res = await db.execute(
        select(User.device, func.count(User.id)).where(User.device.isnot(None)).group_by(User.device)
    )
    device_distribution = {r[0] or "Telefon": r[1] for r in device_res.all()}

    style_res = await db.execute(
        select(User.play_style, func.count(User.id)).where(User.play_style.isnot(None)).group_by(User.play_style)
    )
    play_style_distribution = {r[0] or "Assaulter": r[1] for r in style_res.all()}

    # 7. Generate High-Res Barchart Buckets
    buckets = []
    if timeframe == "day":
        # 24 hourly buckets: from now - 23h to now
        start_bucket = now_naive - timedelta(hours=23)
        for h in range(24):
            slot_time = start_bucket + timedelta(hours=h)
            slot_start = slot_time.replace(minute=0, second=0, microsecond=0)
            slot_end = slot_start + timedelta(hours=1)
            buckets.append({
                "key": slot_start.strftime("%Y-%m-%d %H:00"),
                "label": slot_start.strftime("%H:00"),
                "slot_start": slot_start,
                "slot_end": slot_end,
                "new_users": 0,
                "active_users": 0,
                "tasks": 0,
                "coins_volume": 0
            })
    elif timeframe == "week":
        # 7 daily buckets: from now - 6 days to now
        start_bucket = (now_naive - timedelta(days=6)).replace(hour=0, minute=0, second=0, microsecond=0)
        day_names_uz = ["Du", "Se", "Cho", "Pa", "Ju", "Sha", "Ya"]
        for d in range(7):
            slot_start = start_bucket + timedelta(days=d)
            slot_end = slot_start + timedelta(days=1)
            weekday_str = day_names_uz[slot_start.weekday()]
            buckets.append({
                "key": slot_start.strftime("%Y-%m-%d"),
                "label": f"{weekday_str} {slot_start.day}",
                "slot_start": slot_start,
                "slot_end": slot_end,
                "new_users": 0,
                "active_users": 0,
                "tasks": 0,
                "coins_volume": 0
            })
    elif timeframe == "month":
        # 30 daily buckets: from now - 29 days to now
        start_bucket = (now_naive - timedelta(days=29)).replace(hour=0, minute=0, second=0, microsecond=0)
        months_short = ["Yan", "Fev", "Mar", "Apr", "May", "Iyun", "Iyul", "Avg", "Sen", "Okt", "Noy", "Dek"]
        for d in range(30):
            slot_start = start_bucket + timedelta(days=d)
            slot_end = slot_start + timedelta(days=1)
            month_label = months_short[slot_start.month - 1]
            buckets.append({
                "key": slot_start.strftime("%Y-%m-%d"),
                "label": f"{slot_start.day}-{month_label}",
                "slot_start": slot_start,
                "slot_end": slot_end,
                "new_users": 0,
                "active_users": 0,
                "tasks": 0,
                "coins_volume": 0
            })
    else:
        # 12 calendar monthly buckets for 'year' and 'all'
        cur_year = now_naive.year
        cur_month = now_naive.month
        months_uz = ["Yan", "Fev", "Mar", "Apr", "May", "Iyun", "Iyul", "Avg", "Sen", "Okt", "Noy", "Dek"]

        for i in range(11, -1, -1):
            m = cur_month - i
            y = cur_year
            while m <= 0:
                m += 12
                y -= 1
            slot_start = datetime(y, m, 1)
            # End of month
            if m == 12:
                slot_end = datetime(y + 1, 1, 1)
            else:
                slot_end = datetime(y, m + 1, 1)

            buckets.append({
                "key": f"{y}-{m:02d}",
                "label": f"{months_uz[m-1]} {str(y)[2:]}",
                "slot_start": slot_start,
                "slot_end": slot_end,
                "new_users": 0,
                "active_users": 0,
                "tasks": 0,
                "coins_volume": 0
            })

    # Query users and matches timestamps for bucket placement
    users_q = select(User.created_at, User.updated_at, User.coins)
    if start_date:
        users_q = users_q.where((User.created_at >= start_date) | (User.updated_at >= start_date))
    users_rows = (await db.execute(users_q)).all()

    for u_created, u_updated, u_coins in users_rows:
        if u_created:
            for b in buckets:
                if b["slot_start"] <= u_created < b["slot_end"]:
                    b["new_users"] += 1
                    b["coins_volume"] += int(u_coins or 0)
                    break
        if u_updated:
            for b in buckets:
                if b["slot_start"] <= u_updated < b["slot_end"]:
                    b["active_users"] += 1
                    break

    # Query task completions for bucket placement
    tasks_q = select(UserTask.completed_at).where(
        UserTask.status == "completed",
        UserTask.completed_at.isnot(None)
    )
    if start_date:
        tasks_q = tasks_q.where(UserTask.completed_at >= start_date)
    task_rows = (await db.execute(tasks_q)).scalars().all()

    for t_done in task_rows:
        if t_done:
            for b in buckets:
                if b["slot_start"] <= t_done < b["slot_end"]:
                    b["tasks"] += 1
                    break

    # Strip datetime objects for JSON serialization
    clean_buckets = []
    for b in buckets:
        clean_buckets.append({
            "key": b["key"],
            "label": b["label"],
            "new_users": b["new_users"],
            "active_users": b["active_users"],
            "tasks": b.get("tasks", 0),
            "coins_volume": b["coins_volume"]
        })

    uptime_sec = int(time.time() - SERVER_BOOT_TIME)

    return {
        "timeframe": {
            "id": timeframe,
            "label": timeframe_label,
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": now_naive.isoformat()
        },
        "player_dynamics": {
            "total_registered": total_registered,
            "new_players": new_players,
            "new_players_prev": new_players_prev,
            "growth_pct": growth_pct,
            "active_players": active_in_period,
            "dau": dau,
            "wau": wau,
            "mau": mau,
            "inactive_players": inactive_players,
            "churn_rate_pct": churn_rate_pct,
            "retention_rate_pct": retention_rate_pct,
            "verified_players": verified_players,
            "verified_pct": verified_pct,
            "banned_players": banned_players,
            "vip_players": vip_count,
            "avg_elo_rating": avg_elo_rating
        },
        "barchart_data": clean_buckets,
        "tasks_analytics": tasks_analytics,
        "matches_analytics": {
            "total_matches": total_matches,
            "completed_matches": completed_matches,
            "disputed_matches": disputed_matches,
            "dispute_rate_pct": dispute_rate_pct,
            "cancelled_matches": cancelled_matches,
            "active_matches": active_matches_period,
            "completion_rate_pct": completion_rate_pct,
            "server_distribution": server_distribution,
            "device_distribution": device_distribution,
            "play_style_distribution": play_style_distribution
        },
        "economy_analytics": {
            "total_circulating_coins": total_circulating_coins,
            "avg_coins_per_player": avg_coins_per_player,
            "max_coins_player": max_coins_player,
            "total_spins_pool": total_spins_pool,
            "daily_taps_volume": daily_taps_volume,
            "total_energy_pool": total_energy_pool
        },
        "cards_analytics": {
            "total_unlocked_cards": total_unlocked_cards,
            "users_with_cards": users_with_cards,
            "gold_cards_found": gold_cards_found,
            "mythic_cards_found": mythic_cards_found,
            "epic_cards_found": epic_cards_found,
            "avg_cards_per_player": avg_cards_per_player
        },
        "system_health": {
            "status": "OPTIMAL",
            "db_latency_ms": db_latency_ms,
            "uptime_seconds": uptime_sec,
            "uptime_formatted": format_uptime(uptime_sec),
            "sweeper_status": "FAOL (15-daqiqalik auto-guard)",
            "api_health": "ONLINE (100%)"
        },
        "timestamp": now_utc.isoformat()
    }


# --- 2. Slideshow Banners CRUD ---
@router.get("/slideshow")
async def get_slideshow(db: AsyncSession = Depends(get_db)):
    """Get active slideshow banners for Admin Dashboard."""
    from app.api.v1.endpoints.slideshow import DEFAULT_SLIDES
    stmt = select(SystemSetting).where(SystemSetting.key == "slideshow")
    res = await db.execute(stmt)
    setting = res.scalar_one_or_none()
    if not setting or not setting.value_json:
        return {"slides": DEFAULT_SLIDES}
    try:
        raw_slides = json.loads(setting.value_json)
        if not raw_slides:
            return {"slides": DEFAULT_SLIDES}
        normalized = []
        for s in raw_slides:
            normalized.append({
                "id": str(s.get("id", "")),
                "title": s.get("title", ""),
                "badge": s.get("badge", "FX ARENA"),
                "reward_text": s.get("reward_text", ""),
                "description": s.get("description", ""),
                "image_url": s.get("image_url") or "/images/radar_bg.jpg",
                "media_type": s.get("media_type") or ("video" if (s.get("video_url") or "").endswith((".mp4", ".webm", ".mov")) else "image"),
                "video_url": s.get("video_url"),
                "video_duration": int(s.get("video_duration") or 8),
                "button_text": s.get("button_text") or "OCHISH",
                "button_action": s.get("button_action") or "tasks",
                "is_active": bool(s.get("is_active", True)),
                "order": int(s.get("order") or 0)
            })
        return {"slides": normalized}
    except Exception:
        return {"slides": DEFAULT_SLIDES}


@router.put("/slideshow")
async def update_slideshow(
    data: SlideshowUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_slideshow"))
):
    """Update slideshow banners."""
    slides_data = [s.model_dump() for s in data.slides]
    stmt = select(SystemSetting).where(SystemSetting.key == "slideshow")
    res = await db.execute(stmt)
    setting = res.scalar_one_or_none()

    if setting:
        setting.value_json = json.dumps(slides_data, ensure_ascii=False)
        setting.updated_by = admin.username or str(admin.telegram_id)
    else:
        setting = SystemSetting(
            key="slideshow",
            value_json=json.dumps(slides_data, ensure_ascii=False),
            updated_by=admin.username or str(admin.telegram_id)
        )
        db.add(setting)

    await db.commit()
    await log_admin_action(
        db,
        action="UPDATE_SLIDESHOW",
        target="Slideshow Banners",
        details=f"{len(slides_data)} ta slayd yangilandi",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=request.client.host if request.client else None
    )
    return {"status": "success", "slides": slides_data}


UPLOAD_SLIDES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(__file__)))), "static", "uploads", "slides")
os.makedirs(UPLOAD_SLIDES_DIR, exist_ok=True)


@router.post("/slideshow/upload-media")
async def upload_slideshow_media(
    file: UploadFile = File(...),
    admin: AdminUser = Depends(require_permission("can_manage_slideshow"))
):
    """Upload slide image or short video directly from device."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="Fayl tanlanmadi.")
    
    ext = os.path.splitext(file.filename)[1].lower()
    allowed_images = [".jpg", ".jpeg", ".png", ".webp", ".gif"]
    allowed_videos = [".mp4", ".webm", ".mov", ".m4v", ".ogg"]
    
    if ext in allowed_images:
        media_type = "image"
    elif ext in allowed_videos:
        media_type = "video"
    else:
        raise HTTPException(
            status_code=400,
            detail=f"Qo'llab-quvvatlanmaydigan fayl: {ext}. Faqat rasm (JPG, PNG, WEBP, GIF) yoki qisqa video (MP4, WEBM) mumkin."
        )
    
    max_slide_bytes = 30 * 1024 * 1024  # 30 MB
    chunk_size = 64 * 1024
    chunks = []
    total_size = 0
    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        total_size += len(chunk)
        if total_size > max_slide_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Fayl hajmi 30MB dan oshmasligi kerak."
            )
        chunks.append(chunk)
    content = b"".join(chunks)
    
    safe_name = f"slide_{int(time.time())}_{secrets.token_hex(4)}{ext}"
    file_path = os.path.join(UPLOAD_SLIDES_DIR, safe_name)
    with open(file_path, "wb") as f:
        f.write(content)
        
    url = f"/static/uploads/slides/{safe_name}"
    return {
        "status": "success",
        "url": url,
        "media_type": media_type,
        "filename": safe_name,
        "original_name": file.filename,
        "size": len(content)
    }


# --- 3. System Protocol & Rules CRUD ---
@router.get("/rules")
async def get_system_rules(db: AsyncSession = Depends(get_db)):
    """Get system rules in 3 languages."""
    stmt = select(SystemSetting).where(SystemSetting.key == "system_rules")
    res = await db.execute(stmt)
    setting = res.scalar_one_or_none()
    if not setting:
        return {"rules": {}}
    return {"rules": json.loads(setting.value_json)}


@router.put("/rules")
async def update_system_rules(
    data: SystemRulesUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_rules"))
):
    """Update system rules and protocol in 3 languages."""
    rules_dict = data.model_dump()
    stmt = select(SystemSetting).where(SystemSetting.key == "system_rules")
    res = await db.execute(stmt)
    setting = res.scalar_one_or_none()

    if setting:
        setting.value_json = json.dumps(rules_dict, ensure_ascii=False)
        setting.updated_by = admin.username or str(admin.telegram_id)
    else:
        setting = SystemSetting(
            key="system_rules",
            value_json=json.dumps(rules_dict, ensure_ascii=False),
            updated_by=admin.username or str(admin.telegram_id)
        )
        db.add(setting)

    await db.commit()
    await log_admin_action(
        db,
        action="UPDATE_RULES",
        target="System Rules & Protocol",
        details="Qonun-qoidalar matnlari yangilandi",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=request.client.host if request.client else None
    )
    return {"status": "success", "rules": rules_dict}


# --- 3B. Onboarding Questions Management ---
DEFAULT_ONBOARDING_QUESTIONS = [
    {
        "step": 1,
        "title": "PUBG Mobile ID raqamingizni kiriting:",
        "title_uz": "PUBG Mobile ID raqamingizni kiriting:",
        "field_name": "pubg_id",
        "description": "10 xonali raqamli UID (namuna: 5192840192)",
        "options": []
    },
    {
        "step": 2,
        "title": "O'yindagi nikneymingiz (In-game name):",
        "title_uz": "O'yindagi nikneymingiz (In-game name):",
        "field_name": "in_game_name",
        "description": "O'yindagi rasmiy nikneymingiz (kamida 2 ta belgi)",
        "options": []
    },
    {
        "step": 3,
        "title": "Qaysi serverda o'ynaysiz?",
        "title_uz": "Qaysi serverda o'ynaysiz?",
        "field_name": "server",
        "description": "Eng past ping beruvchi asosiy mintaqa",
        "options": [
            {"label": "🇪🇺 YEVROPA (Europe)", "value": "Yevropa"},
            {"label": "🇦🇪 YAQIN SHARQ (Middle East)", "value": "Yaqin Sharq"},
            {"label": "🇸🇬 OSIYO (Asia)", "value": "Osiyo"}
        ]
    },
    {
        "step": 4,
        "title": "Asosiy qurilmangiz / FPS imkoniyati?",
        "title_uz": "Asosiy qurilmangiz / FPS imkoniyati?",
        "field_name": "device",
        "description": "Qurilmaning ekrandagi kadrlar yangilanish chastotasi",
        "options": [
            {"label": "⚡ 45 FPS (Kam quvvatli / Barqaror)", "value": "45 FPS"},
            {"label": "🎮 60 FPS (Standart / Smooth)", "value": "60 FPS"},
            {"label": "🔥 90 FPS (Ultra Smooth / Esports)", "value": "90 FPS"},
            {"label": "🚀 120 FPS (Extreme / Flagship)", "value": "120 FPS"}
        ]
    },
    {
        "step": 5,
        "title": "Jangovar uslubingiz va asosiy rolingiz?",
        "title_uz": "Jangovar uslubingiz va asosiy rolingiz?",
        "field_name": "play_style",
        "description": "TDM 1v1 va turnirlardagi asosiy o'yin taktikangiz",
        "options": [
            {"label": "⚡ ASSAULTER (Shturm)", "value": "Assaulter"},
            {"label": "🎯 SNIPER (Snayper)", "value": "Sniper"},
            {"label": "🛡️ SUPPORT (Taktik)", "value": "Support"}
        ]
    }
]


@router.get("/onboarding-questions")
async def get_onboarding_questions(db: AsyncSession = Depends(get_db)):
    """Get onboarding question list for Admin Dashboard."""
    stmt = select(SystemSetting).where(SystemSetting.key == "onboarding_questions")
    res = await db.execute(stmt)
    setting = res.scalar_one_or_none()
    if not setting or not setting.value_json:
        return {"questions": DEFAULT_ONBOARDING_QUESTIONS}
    try:
        raw_questions = json.loads(setting.value_json)
        if not raw_questions:
            return {"questions": DEFAULT_ONBOARDING_QUESTIONS}
        normalized = []
        for idx, q in enumerate(raw_questions):
            title = q.get("title") or q.get("title_uz") or f"Savol #{idx + 1}"
            normalized.append({
                "step": int(q.get("step") or (idx + 1)),
                "title": title,
                "title_uz": title,
                "field_name": q.get("field_name") or f"field_{idx + 1}",
                "description": q.get("description") or "",
                "options": q.get("options") or []
            })
        return {"questions": normalized}
    except Exception:
        return {"questions": DEFAULT_ONBOARDING_QUESTIONS}


@router.put("/onboarding-questions")
async def update_onboarding_questions(
    data: OnboardingSettingsUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_onboarding"))
):
    """Update onboarding question list."""
    q_data = []
    for idx, q in enumerate(data.questions):
        dumped = q.model_dump()
        title = dumped.get("title") or dumped.get("title_uz") or f"Savol #{idx + 1}"
        dumped["step"] = idx + 1
        dumped["title"] = title
        dumped["title_uz"] = title
        q_data.append(dumped)

    stmt = select(SystemSetting).where(SystemSetting.key == "onboarding_questions")
    res = await db.execute(stmt)
    setting = res.scalar_one_or_none()

    if setting:
        setting.value_json = json.dumps(q_data, ensure_ascii=False)
        setting.updated_by = admin.username or str(admin.telegram_id)
    else:
        setting = SystemSetting(
            key="onboarding_questions",
            value_json=json.dumps(q_data, ensure_ascii=False),
            updated_by=admin.username or str(admin.telegram_id)
        )
        db.add(setting)

    await db.commit()
    await log_admin_action(
        db,
        action="UPDATE_ONBOARDING",
        target="Onboarding Questions",
        details=f"{len(q_data)} ta onboarding savoli yangilandi",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=request.client.host if request.client else None
    )
    return {"status": "success", "message": "Onboarding savollari muvaffaqiyatli saqlandi", "questions": q_data}


# --- 4. Sub-Admin & Super Admin Management ---
@router.get("/subadmins", response_model=List[SubAdminResponse])
async def list_subadmins(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_subadmins"))
):
    """List all sub-admins and their enabled permissions."""
    stmt = select(AdminUser).order_by(AdminUser.created_at.desc())
    res = await db.execute(stmt)
    admins = res.scalars().all()

    response = []
    for a in admins:
        perms = ["*"] if a.role == "super_admin" else [
            p.permission_key for p in a.permissions if p.is_enabled
        ]
        response.append(SubAdminResponse(
            id=a.id,
            telegram_id=a.telegram_id,
            username=a.username,
            full_name=a.full_name,
            role=a.role,
            is_active=a.is_active,
            permissions=perms,
            created_at=a.created_at,
            last_login_at=a.last_login_at
        ))
    return response


@router.post("/subadmins", response_model=SubAdminResponse)
async def create_subadmin(
    sub_data: SubAdminCreateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_super_admin)
):
    """
    Create a new Sub-Admin:
    - Generates a secure random password
    - Stores bcrypt hash
    - Configures toggled permissions
    - Sends Telegram notification with password & button access
    """
    # Check if telegram_id already registered
    existing_stmt = select(AdminUser).where(AdminUser.telegram_id == sub_data.telegram_id)
    res = await db.execute(existing_stmt)
    if res.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Ushbu Telegram ID bilan allaqachon admin mavjud"
        )

    # Generate random 10-character password guaranteed to satisfy complexity rules
    raw_password = generate_compliant_password(10)
    pwd_hash = hash_password(raw_password)

    new_admin = AdminUser(
        telegram_id=sub_data.telegram_id,
        username=sub_data.username,
        full_name=sub_data.full_name or f"Sub-Admin {sub_data.telegram_id}",
        password_hash=pwd_hash,
        role="sub_admin",
        is_active=True
    )
    db.add(new_admin)
    await db.flush()

    # Assign permissions
    for p_key in sub_data.permissions:
        db.add(AdminPermission(
            admin_id=new_admin.id,
            permission_key=p_key,
            is_enabled=True
        ))

    # Synchronize User table role
    stmt_u = select(User).where(User.telegram_id == sub_data.telegram_id)
    res_u = await db.execute(stmt_u)
    user_u = res_u.scalar_one_or_none()
    if user_u:
        user_u.role = "admin"
    else:
        db.add(User(
            telegram_id=sub_data.telegram_id,
            username=sub_data.username,
            role="admin",
            language="uz",
            coins=10000
        ))

    await db.commit()

    # Register admin in live services
    bot_menu_service.register_admin(sub_data.telegram_id)
    mandatory_sub_service.register_admin(sub_data.telegram_id)

    # Send Telegram notification to new Sub-Admin
    telegram_delivered = False
    delivery_note = None
    try:
        from app.bot.bot import bot
        from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
        
        admin_webapp_url = bot_menu_service.get_admin_url()
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="📱 Admin Panel (Mini App)", web_app=WebAppInfo(url=admin_webapp_url))],
            [InlineKeyboardButton(text="🌐 Brauzerda Ochish", url=admin_webapp_url)]
        ])
        reply_kb = bot_menu_service.build_main_keyboard(lang="uz", is_admin=True, telegram_id=sub_data.telegram_id)
        
        await bot.send_message(
            chat_id=sub_data.telegram_id,
            text=(
                f"🛡️ <b>Tabriklaymiz! Siz FX ARENA tizimida Sub-Admin etib tayinlandingiz.</b>\n\n"
                f"🔑 <b>Kirish parolingiz:</b> <code>{raw_password}</code>\n"
                f"👤 <b>Telegram ID:</b> <code>{sub_data.telegram_id}</code>\n\n"
                f"Sizga ruxsat etilgan bo'limlar bilan mobil admin paneldan foydalanishingiz mumkin."
            ),
            reply_markup=kb,
            parse_mode="HTML"
        )
        await bot.send_message(
            chat_id=sub_data.telegram_id,
            text="✅ Chat pastki menyusiga <b>🛡️ Admin Panel</b> boshqaruv tugmasi faollashtirildi.",
            reply_markup=reply_kb,
            parse_mode="HTML"
        )
        telegram_delivered = True
        delivery_note = "Telegram bot orqali muvaffaqiyatli yetkazildi."
    except Exception as e:
        telegram_delivered = False
        delivery_note = f"Telegram bot orqali yetkazib bo'lmadi ({type(e).__name__}). Foydalanuvchi botni ishga tushirmagan bo'lishi mumkin."

    await log_admin_action(
        db,
        action="CREATE_SUBADMIN",
        target=f"Sub-Admin ({sub_data.telegram_id})",
        details=f"Yangi sub-admin qo'shildi. Ruxsatlar: {', '.join(sub_data.permissions)} | Telegram holati: {'Yetkazildi' if telegram_delivered else 'Yetkazilmadi'}",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=request.client.host if request.client else None
    )

    return SubAdminResponse(
        id=new_admin.id,
        telegram_id=new_admin.telegram_id,
        username=new_admin.username,
        full_name=new_admin.full_name,
        role=new_admin.role,
        is_active=new_admin.is_active,
        permissions=sub_data.permissions,
        created_at=new_admin.created_at,
        generated_password=raw_password,
        telegram_delivered=telegram_delivered,
        delivery_note=delivery_note
    )


@router.patch("/subadmins/{admin_id}", response_model=SubAdminResponse)
async def update_subadmin(
    admin_id: int,
    update_data: SubAdminUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_super_admin)
):
    """Update sub-admin's permissions (on/off toggles), status, or reset password."""
    stmt = select(AdminUser).where(AdminUser.id == admin_id)
    res = await db.execute(stmt)
    target_admin = res.scalar_one_or_none()

    if not target_admin:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Admin topilmadi")

    # Hardcoded protection for root owner 843508714
    if target_admin.telegram_id == 843508714 and admin.telegram_id != 843508714:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Asosiy Tizim Egasi (Root Owner - 843508714) hisobini faqat uning o'zi o'zgartira oladi!"
        )

    if target_admin.role == "super_admin" and target_admin.id != admin.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Boshqa super adminni tahrirlab bo'lmaydi")

    new_password = None
    if update_data.regenerate_password:
        new_password = generate_compliant_password(10)
        target_admin.password_hash = hash_password(new_password)

    if update_data.full_name is not None:
        target_admin.full_name = update_data.full_name

    if update_data.is_active is not None:
        target_admin.is_active = update_data.is_active

    # Update permissions if provided
    if update_data.permissions is not None:
        # Delete existing permissions
        await db.execute(delete(AdminPermission).where(AdminPermission.admin_id == admin_id))
        for p_key in update_data.permissions:
            db.add(AdminPermission(admin_id=admin_id, permission_key=p_key, is_enabled=True))

    await db.commit()

    # Re-fetch permissions
    perms_stmt = select(AdminPermission.permission_key).where(
        AdminPermission.admin_id == admin_id,
        AdminPermission.is_enabled == True
    )
    perms_res = await db.execute(perms_stmt)
    updated_perms = perms_res.scalars().all()

    # If new password generated, notify on Telegram
    telegram_delivered = False
    delivery_note = None
    if new_password:
        try:
            from app.bot.bot import bot
            await bot.send_message(
                chat_id=target_admin.telegram_id,
                text=(
                    f"🔄 <b>FX TDM Admin Panel parolingiz yangilandi:</b>\n\n"
                    f"🔑 <b>Yangi parol:</b> <code>{new_password}</code>"
                ),
                parse_mode="HTML"
            )
            telegram_delivered = True
            delivery_note = "Telegram bot orqali yangi parol yetkazildi."
        except Exception as e:
            telegram_delivered = False
            delivery_note = f"Telegram bot orqali yetkazib bo'lmadi ({type(e).__name__}). Foydalanuvchi botni ishga tushirmagan bo'lishi mumkin."

    details_msg = "Admin ma'lumotlari yoki ruxsatnomalari yangilandi"
    if new_password:
        details_msg += f" (Parol yangilandi: {'Telegram yetkazildi' if telegram_delivered else 'Telegram yetkazilmadi'})"
    if update_data.is_active is not None:
        details_msg += f" (Status: {'Faol' if target_admin.is_active else 'Muzlatilgan'})"

    await log_admin_action(
        db,
        action="UPDATE_SUBADMIN",
        target=f"Admin #{admin_id} ({target_admin.telegram_id})",
        details=details_msg,
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=request.client.host if request.client else None
    )

    return SubAdminResponse(
        id=target_admin.id,
        telegram_id=target_admin.telegram_id,
        username=target_admin.username,
        full_name=target_admin.full_name,
        role=target_admin.role,
        is_active=target_admin.is_active,
        permissions=list(updated_perms),
        created_at=target_admin.created_at,
        last_login_at=target_admin.last_login_at,
        generated_password=new_password,
        telegram_delivered=telegram_delivered,
        delivery_note=delivery_note
    )


@router.delete("/subadmins/{admin_id}")
async def delete_subadmin(
    admin_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_super_admin)
):
    """Delete a sub-admin account."""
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

    if target.role == "super_admin":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Super adminni o'chirib bo'lmaydi")

    target_tg_id = target.telegram_id
    await db.delete(target)
    await db.commit()

    bot_menu_service.unregister_admin(target_tg_id)
    mandatory_sub_service.unregister_admin(target_tg_id)

    await log_admin_action(
        db,
        action="DELETE_SUBADMIN",
        target=f"Admin #{admin_id}",
        details=f"Sub-admin o'chirildi (Telegram ID: {target.telegram_id})",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=request.client.host if request.client else None
    )
    return {"status": "success", "message": "Sub-admin muvaffaqiyatli o'chirildi"}


# --- 6. Security Audit & Anti-Cheat Fraud Inspection Logs ---
@router.get("/audit-logs")
async def get_admin_audit_logs(
    action: Optional[str] = Query(None, description="Action filter, e.g. RESOLVE_DISPUTE, CREATE_SUBADMIN"),
    search: Optional[str] = Query(None, description="Search keyword in target or details"),
    page: int = Query(1, ge=1),
    limit: int = Query(25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_subadmins"))
):
    """Retrieve paginated audit logs of administrative actions for security tracking."""
    query = select(AdminAuditLog).order_by(AdminAuditLog.created_at.desc())
    count_query = select(func.count(AdminAuditLog.id))

    filters = []
    if action and action != "all":
        filters.append(AdminAuditLog.action == action)
    if search:
        s = f"%{search.strip()}%"
        filters.append(or_(
            AdminAuditLog.target.ilike(s),
            AdminAuditLog.details.ilike(s),
            AdminAuditLog.admin_name.ilike(s)
        ))

    if filters:
        from sqlalchemy import and_
        query = query.where(and_(*filters))
        count_query = count_query.where(and_(*filters))

    total = await db.scalar(count_query) or 0
    offset = (page - 1) * limit
    res = await db.execute(query.offset(offset).limit(limit))
    rows = res.scalars().all()

    items = []
    for r in rows:
        items.append({
            "id": r.id,
            "admin_id": r.admin_id,
            "admin_name": r.admin_name or "Noma'lum Admin",
            "action": r.action,
            "target": r.target,
            "details": r.details,
            "ip_address": r.ip_address or "Noma'lum IP",
            "created_at": r.created_at.isoformat() if r.created_at else None
        })

    return {
        "items": items,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": (total + limit - 1) // limit
    }


@router.get("/fraud-logs")
async def get_anti_cheat_fraud_logs(
    agent_type: Optional[str] = Query(None, description="gemini_anti_cheat, deepseek_admin_query, etc."),
    status_filter: Optional[str] = Query(None, description="fraud_detected, suspicious, error, success"),
    search: Optional[str] = Query(None, description="Search keyword in prompt or response summary"),
    page: int = Query(1, ge=1),
    limit: int = Query(25, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_view_matches"))
):
    """Retrieve AI Anti-Cheat and fraud detection logs for disputed matches."""
    query = select(AILog).order_by(AILog.created_at.desc())
    count_query = select(func.count(AILog.id))

    filters = []
    if agent_type and agent_type != "all":
        filters.append(AILog.agent_type == agent_type)
    if status_filter and status_filter != "all":
        filters.append(AILog.status == status_filter)
    if search:
        s = f"%{search.strip()}%"
        filters.append(or_(
            AILog.prompt_summary.ilike(s),
            AILog.response_summary.ilike(s)
        ))

    if filters:
        from sqlalchemy import and_
        query = query.where(and_(*filters))
        count_query = count_query.where(and_(*filters))

    total = await db.scalar(count_query) or 0
    offset = (page - 1) * limit
    res = await db.execute(query.offset(offset).limit(limit))
    rows = res.scalars().all()

    items = []
    for r in rows:
        items.append({
            "id": r.id,
            "user_id": r.user_id,
            "match_id": r.match_id,
            "agent_type": r.agent_type,
            "prompt_summary": r.prompt_summary,
            "response_summary": r.response_summary,
            "status": r.status,
            "created_at": r.created_at.isoformat() if r.created_at else None
        })

    return {
        "items": items,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": (total + limit - 1) // limit
    }

