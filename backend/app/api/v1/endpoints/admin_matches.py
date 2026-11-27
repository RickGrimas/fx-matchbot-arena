import re
import unicodedata
from datetime import datetime, timedelta, timezone
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from sqlalchemy import select, func, desc, or_, and_, cast, String
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.core.security import (
    get_current_admin,
    require_permission,
    log_admin_action
)
from app.models.admin_user import AdminUser
from app.models.match import Match
from app.models.user import User
from app.models.rating_history import RatingHistory
from app.schemas.admin import (
    DisputeResolveRequest,
    RatingTelemetryItem
)
from app.services.matchmaking_service import apply_available_booster_if_any

router = APIRouter()


def _clean_str(s: str) -> str:
    if not s:
        return ""
    s = unicodedata.normalize("NFKC", str(s)).lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


def _compact_str(s: str) -> str:
    if not s:
        return ""
    s = unicodedata.normalize("NFKC", str(s)).lower()
    return re.sub(r"[^a-z0-9]+", "", s)


# --- 1. Match List & Dispute Filter ---
@router.get("")
async def list_matches(
    status_filter: Optional[str] = Query(None, description="all, disputed, in_progress, completed, cancelled"),
    search: Optional[str] = Query(None, description="Search by Player PUBG ID or Match ID"),
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_view_matches"))
):
    """List archived and active matches with full host/guest intel."""
    query = (
        select(Match)
        .options(
            selectinload(Match.host),
            selectinload(Match.guest),
            selectinload(Match.winner)
        )
        .order_by(Match.created_at.desc())
    )

    where_conditions = []
    if status_filter and status_filter != "all":
        where_conditions.append(Match.status == status_filter)

    search_clean = (search or "").strip()
    if search_clean:
        num_clean = search_clean.lstrip("#").strip()
        num_id = int(num_clean) if num_clean.isdigit() else None

        match_conditions = []
        if num_id is not None and num_id < 2147483647:
            match_conditions.append(Match.id == num_id)
            match_conditions.append(cast(Match.id, String).ilike(f"%{num_clean}%"))
        match_conditions.append(Match.room_code.ilike(f"%{search_clean}%"))
        match_conditions.append(Match.verifier_code.ilike(f"%{search_clean}%"))

        # Intelligent User Matching (Host & Guest dual-sided)
        users = (await db.execute(select(User.id, User.pubg_id, User.in_game_name, User.username))).all()
        c_search = _clean_str(search_clean)
        compact_search = _compact_str(search_clean)
        words = [w for w in c_search.split() if w not in ("vs", "v", "va", "and")]

        single_matched_uids = set()
        word_user_map = {w: set() for w in words}

        for u in users:
            uid = u.id
            u_text = f"{u.pubg_id or ''} {u.in_game_name or ''} {u.username or ''}"
            u_clean = _clean_str(u_text)
            u_compact = _compact_str(u_text)

            # Check full phrase or all search words
            if (c_search and (c_search in u_clean or compact_search in u_compact)) or (words and all(w in u_clean or w in u_compact for w in words)):
                single_matched_uids.add(uid)

            for w in words:
                if w in u_clean or w in u_compact:
                    word_user_map[w].add(uid)

        user_conditions = []
        if single_matched_uids:
            user_conditions.append(Match.host_id.in_(single_matched_uids))
            user_conditions.append(Match.guest_id.in_(single_matched_uids))

        # Dual-sided multi-player condition:
        # If admin entered 2 or more words (e.g. 'Wolf Falcon' or '5100000003 5100000002')
        # where host matches some word(s) and guest matches other word(s)
        if len(words) >= 2:
            for i in range(1, len(words)):
                words_a = words[:i]
                words_b = words[i:]
                uids_a = set.intersection(*(word_user_map[w] for w in words_a)) if words_a and all(word_user_map[w] for w in words_a) else set()
                uids_b = set.intersection(*(word_user_map[w] for w in words_b)) if words_b and all(word_user_map[w] for w in words_b) else set()
                if uids_a and uids_b:
                    user_conditions.append(and_(Match.host_id.in_(uids_a), Match.guest_id.in_(uids_b)))
                    user_conditions.append(and_(Match.host_id.in_(uids_b), Match.guest_id.in_(uids_a)))

        combined_search_conditions = match_conditions + user_conditions
        if combined_search_conditions:
            where_conditions.append(or_(*combined_search_conditions))
        else:
            # Query did not match any match ID, verifier code, or user
            where_conditions.append(Match.id == -1)

    for cond in where_conditions:
        query = query.where(cond)

    # Count total with same where filters applied
    count_stmt = select(func.count(Match.id))
    for cond in where_conditions:
        count_stmt = count_stmt.where(cond)
    total_count = await db.scalar(count_stmt) or 0

    # Pagination
    offset = (page - 1) * limit
    query = query.offset(offset).limit(limit)
    res = await db.execute(query)
    matches = res.scalars().all()

    items = []
    for m in matches:
        items.append({
            "id": m.id,
            "status": m.status,
            "created_at": m.created_at.isoformat() if m.created_at else None,
            "expires_at": m.expires_at.isoformat() if m.expires_at else None,
            "verifier_code": m.verifier_code,
            "room_code": m.room_code,
            "host_score": m.host_score,
            "guest_score": m.guest_score,
            "winner_id": m.winner_id,
            "dispute_reason": m.dispute_reason,
            "is_afk_reported": m.is_afk_reported,
            "ai_verified": m.ai_verified,
            "ai_confidence": m.ai_confidence,
            "host_screenshot_url": m.host_screenshot_url,
            "guest_screenshot_url": m.guest_screenshot_url,
            "host": {
                "id": m.host.id if m.host else None,
                "telegram_id": m.host.telegram_id if m.host else None,
                "pubg_id": m.host.pubg_id if m.host else None,
                "in_game_name": m.host.in_game_name if m.host else None,
                "avatar_url": m.host.avatar_url if m.host else None,
                "elo_rating": m.host.elo_rating if m.host else 0.0,
                "server": m.host.server if m.host else "Yevropa"
            } if m.host else None,
            "guest": {
                "id": m.guest.id if m.guest else None,
                "telegram_id": m.guest.telegram_id if m.guest else None,
                "pubg_id": m.guest.pubg_id if m.guest else None,
                "in_game_name": m.guest.in_game_name if m.guest else None,
                "avatar_url": m.guest.avatar_url if m.guest else None,
                "elo_rating": m.guest.elo_rating if m.guest else 0.0,
                "server": m.guest.server if m.guest else "Yevropa"
            } if m.guest else None
        })

    return {
        "items": items,
        "total": total_count,
        "page": page,
        "limit": limit,
        "total_pages": (total_count + limit - 1) // limit
    }


# --- 2. Single Match Detail (Side-by-Side Screenshots) ---
@router.get("/{match_id}")
async def get_match_detail(
    match_id: int,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_view_matches"))
):
    """Retrieve full details of a single match for judicial dispute review."""
    stmt = (
        select(Match)
        .options(
            selectinload(Match.host),
            selectinload(Match.guest),
            selectinload(Match.winner)
        )
        .where(Match.id == match_id)
    )
    res = await db.execute(stmt)
    m = res.scalar_one_or_none()

    if not m:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match topilmadi")

    return {
        "id": m.id,
        "status": m.status,
        "created_at": m.created_at.isoformat() if m.created_at else None,
        "verifier_code": m.verifier_code,
        "room_code": m.room_code,
        "host_score": m.host_score,
        "guest_score": m.guest_score,
        "winner_id": m.winner_id,
        "dispute_reason": m.dispute_reason,
        "is_afk_reported": m.is_afk_reported,
        "ai_verified": m.ai_verified,
        "ai_confidence": m.ai_confidence,
        "host_screenshot_url": m.host_screenshot_url,
        "guest_screenshot_url": m.guest_screenshot_url,
        "host": {
            "id": m.host.id if m.host else None,
            "pubg_id": m.host.pubg_id if m.host else None,
            "in_game_name": m.host.in_game_name if m.host else None,
            "elo_rating": m.host.elo_rating if m.host else 0.0,
            "telegram_id": m.host.telegram_id if m.host else None
        } if m.host else None,
        "guest": {
            "id": m.guest.id if m.guest else None,
            "pubg_id": m.guest.pubg_id if m.guest else None,
            "in_game_name": m.guest.in_game_name if m.guest else None,
            "elo_rating": m.guest.elo_rating if m.guest else 0.0,
            "telegram_id": m.guest.telegram_id if m.guest else None
        } if m.guest else None
    }


# --- 3. Dispute Resolution Console ---
@router.post("/{match_id}/resolve")
async def resolve_dispute(
    match_id: int,
    data: DisputeResolveRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_resolve_disputes"))
):
    """
    Arbitration resolution:
    - action: 'award_host', 'award_guest', 'void_match'
    - Updates match winner and status
    - Updates ELO ratings and records history
    - Applies penalty if specified
    - Sends Telegram notification to both participants
    """
    stmt = (
        select(Match)
        .options(selectinload(Match.host), selectinload(Match.guest))
        .where(Match.id == match_id)
    )
    res = await db.execute(stmt)
    match = res.scalar_one_or_none()

    if not match:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match topilmadi")

    host = match.host
    guest = match.guest
    resolution_desc = data.resolution_note or "Hakam tomonidan hal qilindi"
    award_pts = round(float(data.award_points) if data.award_points is not None and data.award_points > 0 else 5.0, 1)

    if data.action == "award_host":
        award_pts, _ = await apply_available_booster_if_any(db, host, match.id, award_pts)
        match.winner_id = host.id
        match.status = "completed"
        match.dispute_reason = f"Hakam qarori (Host g'olib): {resolution_desc}"
        
        # ELO adjustments
        m_wpn = getattr(match, 'weapon', 'M416') or 'M416'
        old_host_elo = host.elo_rating
        host.elo_rating = round(host.elo_rating + award_pts, 1)
        host.wins += 1
        host.matches_played += 1
        if m_wpn == "M24":
            host.m24_elo = round((host.m24_elo or 0.0) + award_pts, 1)
            host.m24_wins = (host.m24_wins or 0) + 1
            host.m24_matches = (host.m24_matches or 0) + 1
        else:
            base_elo = host.m416_elo if (host.m416_elo or 0.0) > 0 else old_host_elo
            host.m416_elo = round(base_elo + award_pts, 1)
            host.m416_wins = (host.m416_wins or 0) + 1
            host.m416_matches = (host.m416_matches or 0) + 1
        
        db.add(RatingHistory(
            user_id=host.id,
            elo_before=old_host_elo,
            elo_after=host.elo_rating,
            elo_change=award_pts,
            match_id=match.id,
            reason="dispute_award_win"
        ))

        if guest:
            guest.losses += 1
            guest.matches_played += 1
            if m_wpn == "M24":
                guest.m24_losses = (guest.m24_losses or 0) + 1
                guest.m24_matches = (guest.m24_matches or 0) + 1
            else:
                guest.m416_losses = (guest.m416_losses or 0) + 1
                guest.m416_matches = (guest.m416_matches or 0) + 1
            # Normal defeat does not deduct rating unless penalty is specified below

    elif data.action == "award_guest":
        if not guest:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Guest o'yinchi mavjud emas")
        
        award_pts, _ = await apply_available_booster_if_any(db, guest, match.id, award_pts)
        match.winner_id = guest.id
        match.status = "completed"
        match.dispute_reason = f"Hakam qarori (Guest g'olib): {resolution_desc}"

        m_wpn = getattr(match, 'weapon', 'M416') or 'M416'
        old_guest_elo = guest.elo_rating
        guest.elo_rating = round(guest.elo_rating + award_pts, 1)
        guest.wins += 1
        guest.matches_played += 1
        if m_wpn == "M24":
            guest.m24_elo = round((guest.m24_elo or 0.0) + award_pts, 1)
            guest.m24_wins = (guest.m24_wins or 0) + 1
            guest.m24_matches = (guest.m24_matches or 0) + 1
        else:
            base_elo = guest.m416_elo if (guest.m416_elo or 0.0) > 0 else old_guest_elo
            guest.m416_elo = round(base_elo + award_pts, 1)
            guest.m416_wins = (guest.m416_wins or 0) + 1
            guest.m416_matches = (guest.m416_matches or 0) + 1

        db.add(RatingHistory(
            user_id=guest.id,
            elo_before=old_guest_elo,
            elo_after=guest.elo_rating,
            elo_change=award_pts,
            match_id=match.id,
            reason="dispute_award_win"
        ))

        host.losses += 1
        host.matches_played += 1
        if m_wpn == "M24":
            host.m24_losses = (host.m24_losses or 0) + 1
            host.m24_matches = (host.m24_matches or 0) + 1
        else:
            host.m416_losses = (host.m416_losses or 0) + 1
            host.m416_matches = (host.m416_matches or 0) + 1
        # Normal defeat does not deduct rating unless penalty is specified below

    elif data.action == "void_match":
        match.status = "cancelled"
        match.dispute_reason = f"Bekor qilindi: {resolution_desc}"

    # Apply penalty if specified by arbitrator
    if data.penalty_player_id and data.penalty_elo and data.penalty_elo > 0:
        target_user = await db.get(User, data.penalty_player_id)
        if target_user:
            old_elo = target_user.elo_rating
            target_user.elo_rating = max(0.0, round(target_user.elo_rating - data.penalty_elo, 1))
            target_user.weekly_penalties_count += 1
            db.add(RatingHistory(
                user_id=target_user.id,
                elo_before=old_elo,
                elo_after=target_user.elo_rating,
                elo_change=-data.penalty_elo,
                match_id=match.id,
                reason=f"admin_penalty: {resolution_desc}"
            ))

    await db.commit()

    # Real-time SSE notification to both match participants
    try:
        from app.services.sse_manager import sse_manager
        if host and guest:
            await sse_manager.broadcast_match_event(
                host.telegram_id,
                guest.telegram_id,
                "match_settled",
                {
                    "match_id": match.id,
                    "winner_id": match.winner_id,
                    "status": match.status,
                    "resolution_note": resolution_desc
                }
            )
        elif host:
            await sse_manager.send_event(
                host.telegram_id,
                "match_settled",
                {
                    "match_id": match.id,
                    "winner_id": match.winner_id,
                    "status": match.status,
                    "resolution_note": resolution_desc
                }
            )
    except Exception:
        pass


    await db.commit()

    # Send telegram notifications
    try:
        from app.bot.bot import bot
        notification_text = (
            f"⚖️ <b>Hakam Qarori: Match #{match.id}</b>\n\n"
            f"<b>Holat:</b> {match.status.upper()}\n"
            f"<b>Qaror izohi:</b> {resolution_desc}\n"
            f"<b>G'olib:</b> {'Host' if data.action == 'award_host' else 'Guest' if data.action == 'award_guest' else 'O\'yin bekor qilindi'}"
        )
        if host and host.telegram_id:
            await bot.send_message(chat_id=host.telegram_id, text=notification_text, parse_mode="HTML")
        if guest and guest.telegram_id:
            await bot.send_message(chat_id=guest.telegram_id, text=notification_text, parse_mode="HTML")
    except Exception:
        pass

    await log_admin_action(
        db,
        action="RESOLVE_DISPUTE",
        target=f"Match #{match.id}",
        details=f"Qaror: {data.action}. Izoh: {resolution_desc}",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=request.client.host if request.client else None
    )

    return {"status": "success", "match_id": match.id, "action": data.action}


# --- 4. Rating Analytics & Telemetry (Gainers, Fallers, Stable, Inactive) ---
@router.get("/telemetry/ratings", response_model=List[RatingTelemetryItem])
async def get_rating_telemetry(
    timeframe: str = Query("7d", description="24h, 7d, 30d, season"),
    trend: str = Query("all", description="all, gainers, fallers, stable, inactive"),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_view_leaderboard"))
):
    """
    Rating dynamics analysis across timeframe:
    - 🚀 Top Gainers (eng ko'p ko'tarilganlar)
    - 🔻 Top Fallers (eng ko'p tushganlar)
    - ⏸️ Inactive (muallaq / o'ynamayotganlar)
    - ⚖️ Stable (barqaror o'yinchilar)
    """
    now = datetime.now(timezone.utc)
    if timeframe == "24h":
        start_date = now - timedelta(hours=24)
    elif timeframe == "7d":
        start_date = now - timedelta(days=7)
    elif timeframe == "30d":
        start_date = now - timedelta(days=30)
    else:  # season
        start_date = now - timedelta(days=90)

    # Fetch users with rating history sum
    users_stmt = select(User).order_by(User.elo_rating.desc()).limit(limit * 2)
    users_res = await db.execute(users_stmt)
    users = users_res.scalars().all()

    # Calculate delta for each user in timeframe
    items = []
    for u in users:
        # Sum elo changes from rating_history
        delta_stmt = (
            select(func.sum(RatingHistory.elo_change))
            .where(
                RatingHistory.user_id == u.id,
                RatingHistory.created_at >= start_date.replace(tzinfo=None)
            )
        )
        delta_val = await db.scalar(delta_stmt) or 0.0

        # Check matches in timeframe to determine inactivity
        matches_count_stmt = (
            select(func.count(RatingHistory.id))
            .where(
                RatingHistory.user_id == u.id,
                RatingHistory.created_at >= start_date.replace(tzinfo=None)
            )
        )
        recent_matches = await db.scalar(matches_count_stmt) or 0

        # Classify trend
        if recent_matches == 0:
            user_trend = "inactive"
        elif delta_val >= 10.0:
            user_trend = "gainer"
        elif delta_val <= -10.0:
            user_trend = "faller"
        else:
            user_trend = "stable"

        # Filter by trend if requested
        if trend != "all" and user_trend != trend:
            continue

        total_matches = u.matches_played or (u.wins + u.losses)
        win_rate = round((u.wins / total_matches * 100), 1) if total_matches > 0 else 0.0

        items.append(RatingTelemetryItem(
            user_id=u.id,
            pubg_id=u.pubg_id,
            in_game_name=u.in_game_name,
            avatar_url=u.avatar_url,
            server=u.server or "Yevropa",
            current_elo=round(u.elo_rating, 1),
            elo_delta=round(delta_val, 1),
            total_matches=total_matches,
            wins=u.wins,
            losses=u.losses,
            win_rate=win_rate,
            trend=user_trend
        ))

    # Sort based on trend
    if trend == "gainers":
        items.sort(key=lambda x: x.elo_delta, reverse=True)
    elif trend == "fallers":
        items.sort(key=lambda x: x.elo_delta)
    elif trend == "inactive":
        items.sort(key=lambda x: x.current_elo, reverse=True)

    return items[:limit]
