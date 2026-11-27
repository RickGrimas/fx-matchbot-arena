import logging
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List

from app.db.session import get_db
from app.models.season import Season
from app.services.tournament_service import tournament_service
from app.schemas.tournament import (
    TournamentResponse,
    TournamentStartRequest,
    TournamentUpdateSettingsRequest,
    TournamentUpdateDurationRequest,
    TournamentUpdatePrizesRequest,
    TournamentFinalizeRequest,
    TournamentArchiveListItem,
    TournamentLeaderboardSnapshotItem,
)
from app.models.admin_user import AdminUser
from app.core.security import get_current_admin, require_permission

logger = logging.getLogger("fxtdm.admin_tournaments")

router = APIRouter()


@router.get("/active", response_model=Optional[TournamentResponse])
async def get_admin_active_tournament(
    db: AsyncSession = Depends(get_db),
    _admin: AdminUser = Depends(get_current_admin)
):
    """Get active tournament details for Admin HUD management."""
    data = await tournament_service.get_active_tournament(db)
    if not data:
        return None
    return TournamentResponse(**data)


@router.post("/start", response_model=TournamentResponse)
async def start_new_tournament(
    payload: TournamentStartRequest,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_seasons"))
):
    """Start a new tournament window."""
    admin_name = admin.full_name or admin.username or f"Admin #{admin.id}"
    new_t = await tournament_service.start_tournament(db, payload, admin.id, admin_name)
    data = await tournament_service.get_active_tournament(db)
    return TournamentResponse(**data)


@router.patch("/{tournament_id}/settings", response_model=TournamentResponse)
async def update_tournament_settings(
    tournament_id: int,
    payload: TournamentUpdateSettingsRequest,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_seasons"))
):
    """Update all tournament parameters: name, start_date, end_date, prizes, and active status."""
    admin_name = admin.full_name or admin.username or f"Admin #{admin.id}"
    await tournament_service.update_settings(db, tournament_id, payload, admin.id, admin_name)
    data = await tournament_service.get_active_tournament(db)
    if not data:
        # If the tournament was paused or set inactive
        stmt = select(Season).where(Season.id == tournament_id)
        res = await db.execute(stmt)
        t = res.scalar_one_or_none()
        if t:
            return TournamentResponse(
                id=t.id,
                number=t.number,
                name=t.name,
                theme_code=t.theme_code or "genesis",
                status=t.status,
                is_active=t.is_active,
                start_date=t.start_date,
                end_date=t.end_date,
                time_remaining_seconds=0,
                prize_1st=t.prize_1st,
                prize_2nd=t.prize_2nd,
                prize_3rd=t.prize_3rd,
                total_participants=0,
                total_coins_collected=0,
            )
        raise HTTPException(status_code=404, detail="Musobaqa topilmadi")
    return TournamentResponse(**data)


@router.post("/{tournament_id}/pause")
async def pause_tournament(
    tournament_id: int,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_seasons"))
):
    """Pause an active tournament (status: paused, is_active: false)."""
    admin_name = admin.full_name or admin.username or f"Admin #{admin.id}"
    t = await tournament_service.pause_tournament(db, tournament_id, admin.id, admin_name)
    return {
        "success": True,
        "message": f"Musobaqa #{t.number} ('{t.name}') vaqtincha to'xtatildi (pauza)!",
        "tournament_id": t.id,
        "is_active": t.is_active,
        "status": t.status
    }


@router.post("/{tournament_id}/resume")
async def resume_tournament(
    tournament_id: int,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_seasons"))
):
    """Resume a paused tournament."""
    admin_name = admin.full_name or admin.username or f"Admin #{admin.id}"
    t = await tournament_service.resume_tournament(db, tournament_id, admin.id, admin_name)
    data = await tournament_service.get_active_tournament(db)
    return {
        "success": True,
        "message": f"Musobaqa #{t.number} ('{t.name}') muvaffaqiyatli qayta faollashtirildi!",
        "tournament": TournamentResponse(**data) if data else None
    }


@router.patch("/{tournament_id}/duration", response_model=TournamentResponse)
async def update_tournament_duration(
    tournament_id: int,
    payload: TournamentUpdateDurationRequest,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_seasons"))
):
    """Extend, reduce or update tournament deadline."""
    admin_name = admin.full_name or admin.username or f"Admin #{admin.id}"
    await tournament_service.update_duration(db, tournament_id, payload, admin.id, admin_name)
    data = await tournament_service.get_active_tournament(db)
    return TournamentResponse(**data)


@router.patch("/{tournament_id}/prizes", response_model=TournamentResponse)
async def update_tournament_prizes(
    tournament_id: int,
    payload: TournamentUpdatePrizesRequest,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_seasons"))
):
    """Update 1st, 2nd, and 3rd place prizes."""
    admin_name = admin.full_name or admin.username or f"Admin #{admin.id}"
    await tournament_service.update_prizes(db, tournament_id, payload, admin.id, admin_name)
    data = await tournament_service.get_active_tournament(db)
    return TournamentResponse(**data)


@router.post("/{tournament_id}/finalize")
async def finalize_tournament(
    tournament_id: int,
    payload: TournamentFinalizeRequest,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_seasons"))
):
    """
    Finalize active tournament:
    - Freezes standings into immutable archive snapshot
    - Allocates 1st/2nd/3rd place prizes
    - Resets users' tournament coins to 0 (leaving lifetime_coins preserved)
    - Starts the next tournament window if auto_start_next is True
    """
    admin_name = admin.full_name or admin.username or f"Admin #{admin.id}"
    archived_t, next_t, total_users = await tournament_service.finalize_tournament(
        db, tournament_id, payload, admin.id, admin_name
    )

    return {
        "success": True,
        "message": f"Musobaqa #{archived_t.number} ('{archived_t.name}') muvaffaqiyatli yakunlandi va arxivlandi!",
        "archived_tournament": {
            "id": archived_t.id,
            "number": archived_t.number,
            "name": archived_t.name,
            "total_participants": archived_t.total_participants,
            "total_coins_collected": archived_t.total_coins_collected,
        },
        "next_tournament": {
            "id": next_t.id,
            "number": next_t.number,
            "name": next_t.name,
            "end_date": next_t.end_date.isoformat() if next_t.end_date else None,
        } if next_t else None,
        "total_players_processed": total_users
    }


@router.get("/archives", response_model=List[TournamentArchiveListItem])
async def get_tournament_archives(
    db: AsyncSession = Depends(get_db),
    _admin: AdminUser = Depends(get_current_admin)
):
    """Get list of past completed tournaments with their top 3 podium winners."""
    return await tournament_service.get_tournament_archives(db)


@router.get("/archives/{tournament_id}/leaderboard")
async def get_archive_leaderboard(
    tournament_id: int,
    limit: int = Query(100, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    _admin: AdminUser = Depends(get_current_admin)
):
    """Get full standings snapshot for an archived tournament."""
    snapshots, total_count = await tournament_service.get_archive_leaderboard(
        db, tournament_id, limit=limit, offset=offset
    )

    items = [TournamentLeaderboardSnapshotItem.model_validate(s) for s in snapshots]
    return {
        "tournament_id": tournament_id,
        "total": total_count,
        "limit": limit,
        "offset": offset,
        "leaderboard": items
    }


@router.get("/archives/{tournament_id}/export-excel")
async def export_archive_excel(
    tournament_id: int,
    db: AsyncSession = Depends(get_db),
    _admin: AdminUser = Depends(get_current_admin)
):
    """
    Download a cyber-styled Excel spreadsheet of the archived tournament leaderboard.
    Contains: Rank, Nick/Name, PUBG ID, Telegram ID, Phone, Coins Collected,
    Tournament Referrals, Total Referrals, and Prize Won.
    """
    filename, excel_bytes = await tournament_service.export_archive_excel(db, tournament_id)

    return StreamingResponse(
        excel_bytes,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Access-Control-Expose-Headers": "Content-Disposition",
        }
    )


@router.post("/archives/{tournament_id}/send-telegram")
async def send_archive_excel_to_telegram(
    tournament_id: int,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_seasons"))
):
    """
    Send the cyber-styled Excel (.xlsx) file of the archived tournament leaderboard
    directly to the administrator's Telegram chat via @FxCoins_bot.
    Solves mobile Telegram Mini App WKWebView file download limitations.
    """
    from app.bot.bot import bot
    from aiogram.types import BufferedInputFile

    if not bot:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Telegram Bot faol emas yoki token ulanmagan"
        )

    if not admin.telegram_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Administratorning Telegram ID si topilmadi"
        )

    tournament = await db.get(Season, tournament_id)
    if not tournament:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Musobaqa topilmadi")

    filename, excel_bytes = await tournament_service.export_archive_excel(db, tournament_id)
    file_bytes = excel_bytes.getvalue()

    input_file = BufferedInputFile(
        file_bytes,
        filename=filename
    )
    caption = (
        f"📊 <b>FX ARENA — Musobaqa #{tournament.number} Natijalari (Excel)</b>\n\n"
        f"🏆 Musobaqa: <b>{tournament.name}</b>\n"
        f"📅 Sana: <code>{tournament.start_date.strftime('%Y-%m-%d')} — {tournament.end_date.strftime('%Y-%m-%d')}</code>\n"
        f"👥 Ishtirokchilar: <b>{tournament.total_participants} nafar</b>\n"
        f"🪙 Jami to'plangan: <b>{tournament.total_coins_collected:,} FXC</b>\n\n"
        f"👑 Administrator: <b>{admin.full_name or admin.username}</b>\n"
        f"📁 Fayl hajmi: <code>{len(file_bytes) / 1024:.1f} KB</code>\n\n"
        f"✅ <i>Rasmiy musobaqa yakuniy telemetriya hisoboti. Faylni ochib tekshirishingiz mumkin.</i>"
    )

    try:
        await bot.send_document(
            chat_id=admin.telegram_id,
            document=input_file,
            caption=caption,
            parse_mode="HTML"
        )
    except Exception as tg_err:
        logger.error(f"Error sending tournament Excel to Telegram admin #{admin.telegram_id}: {tg_err}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Telegramga fayl yuborishda xatolik yuz berdi: {str(tg_err)}"
        )

    return {
        "success": True,
        "message": f"Excel hisobot Telegram botingizga yuborildi! ({len(file_bytes) / 1024:.1f} KB) 📲",
        "filename": filename,
        "chat_id": admin.telegram_id
    }
