import io
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional, List, Tuple
from sqlalchemy import select, update, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status

from app.models.season import Season
from app.models.season_snapshot import SeasonLeaderboardSnapshot
from app.models.user import User
from app.schemas.tournament import (
    TournamentResponse,
    TournamentStartRequest,
    TournamentUpdateSettingsRequest,
    TournamentUpdateDurationRequest,
    TournamentUpdatePrizesRequest,
    TournamentFinalizeRequest,
    TournamentArchiveListItem,
    TournamentWinnerItem,
    TournamentLeaderboardSnapshotItem,
)
from app.services.excel_export_service import ExcelExportService
from app.core.security import log_admin_action

logger = logging.getLogger("fxtdm.tournaments")


def to_naive_utc(dt: Optional[datetime]) -> Optional[datetime]:
    """
    Safely convert any timezone-aware or ISO datetime into naive UTC datetime.
    Prevents offset-naive vs offset-aware comparisons and asyncpg type mismatches.
    """
    if dt is None:
        return None
    if dt.tzinfo is not None:
        return dt.astimezone(timezone.utc).replace(tzinfo=None)
    return dt


class TournamentService:
    @staticmethod
    async def get_active_tournament(db: AsyncSession) -> Optional[dict]:
        """Fetch currently active tournament with real-time countdown and participant metrics."""
        stmt = select(Season).where(Season.is_active == True).order_by(Season.id.desc()).limit(1)
        res = await db.execute(stmt)
        tournament = res.scalar_one_or_none()

        if not tournament:
            return None

        now = datetime.utcnow()
        end_naive = to_naive_utc(tournament.end_date)
        time_left = max(0, int((end_naive - now).total_seconds())) if end_naive else 0

        # Live telemetry
        active_users_stmt = select(func.count(User.id)).where(
            and_(User.is_banned == False, User.is_bot == False, User.coins > 0)
        )
        total_coins_stmt = select(func.sum(User.coins)).where(
            and_(User.is_banned == False, User.is_bot == False)
        )
        active_count = (await db.execute(active_users_stmt)).scalar_one() or 0
        sum_coins = (await db.execute(total_coins_stmt)).scalar_one() or 0

        return {
            "id": tournament.id,
            "number": tournament.number,
            "name": tournament.name,
            "theme_code": tournament.theme_code or "genesis",
            "status": tournament.status,
            "is_active": tournament.is_active,
            "start_date": to_naive_utc(tournament.start_date),
            "end_date": to_naive_utc(tournament.end_date),
            "time_remaining_seconds": time_left,
            "prize_1st": tournament.prize_1st or "1800 UC",
            "prize_2nd": tournament.prize_2nd or "660 UC",
            "prize_3rd": tournament.prize_3rd or "325 UC",
            "total_participants": active_count,
            "total_coins_collected": sum_coins,
        }

    @staticmethod
    async def start_tournament(
        db: AsyncSession,
        payload: TournamentStartRequest,
        admin_id: int,
        admin_name: str
    ) -> Season:
        """Start a new tournament window with custom dates, duration, prizes, and optional coin reset."""
        # Deactivate any currently active tournament
        await db.execute(
            update(Season).where(Season.is_active == True).values(is_active=False, status="archived")
        )

        count_stmt = select(func.count(Season.id))
        total_count = (await db.execute(count_stmt)).scalar_one() or 0

        now = datetime.utcnow()
        start_date = to_naive_utc(payload.start_date) if payload.start_date else now
        if payload.end_date:
            end_date = to_naive_utc(payload.end_date)
        else:
            end_date = start_date + timedelta(days=payload.duration_days or 14)

        if end_date <= start_date:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tugash sanasi boshlanish sanasidan keyin bo'lishi shart!"
            )

        # Optional: reset participants' tournament coins if requested
        if payload.reset_coins:
            await db.execute(
                update(User).values(
                    coins=0,
                    tournament_referrals=0,
                    updated_at=now
                )
            )

        new_tournament = Season(
            number=total_count + 1,
            name=payload.name.strip(),
            theme_code="genesis",
            status="active",
            is_active=True,
            start_date=start_date,
            end_date=end_date,
            prize_1st=payload.prize_1st,
            prize_2nd=payload.prize_2nd,
            prize_3rd=payload.prize_3rd,
            total_participants=0,
            total_coins_collected=0,
            total_coins_rewarded=0,
            total_matches=0,
            created_at=now,
            updated_at=now,
        )
        db.add(new_tournament)
        await db.commit()
        await db.refresh(new_tournament)

        try:
            from app.api.v1.endpoints.users import invalidate_leaderboard_cache
            invalidate_leaderboard_cache()
        except Exception:
            pass

        # Synchronize event cards for the new tournament
        try:
            from app.services.event_cards_service import event_cards_service
            await event_cards_service.get_active_event_cards(db)
            await event_cards_service.sync_active_cards_to_system_config(db)
        except Exception as e:
            logger.warning(f"Failed to auto-sync event cards on tournament start: {e}")

        await log_admin_action(
            db,
            action="START_TOURNAMENT",
            target=f"Tournament #{new_tournament.number} ({new_tournament.name})",
            details=(
                f"Boshlanish: {start_date.strftime('%Y-%m-%d %H:%M')}, "
                f"Tugash: {end_date.strftime('%Y-%m-%d %H:%M')}. "
                f"Sovrinlar: 🥇 {payload.prize_1st} | 🥈 {payload.prize_2nd} | 🥉 {payload.prize_3rd}. "
                f"Tanga Reset: {payload.reset_coins}"
            ),
            admin_id=admin_id,
            admin_name=admin_name
        )

        return new_tournament

    @staticmethod
    async def update_settings(
        db: AsyncSession,
        tournament_id: int,
        payload: TournamentUpdateSettingsRequest,
        admin_id: int,
        admin_name: str
    ) -> Season:
        """Adjust tournament dates, name, prizes, and active status safely."""
        tournament = await db.get(Season, tournament_id)
        if not tournament:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Musobaqa topilmadi")

        old_start = tournament.start_date
        old_end = tournament.end_date

        if payload.name is not None and payload.name.strip():
            tournament.name = payload.name.strip()

        if payload.start_date is not None:
            tournament.start_date = to_naive_utc(payload.start_date)

        if payload.end_date is not None:
            tournament.end_date = to_naive_utc(payload.end_date)
        elif payload.add_days is not None:
            current_end = to_naive_utc(tournament.end_date) or datetime.utcnow()
            tournament.end_date = current_end + timedelta(days=payload.add_days)
        elif payload.add_hours is not None:
            current_end = to_naive_utc(tournament.end_date) or datetime.utcnow()
            tournament.end_date = current_end + timedelta(hours=payload.add_hours)

        start_naive = to_naive_utc(tournament.start_date)
        end_naive = to_naive_utc(tournament.end_date)
        if end_naive and start_naive and end_naive <= start_naive:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Tugash vaqti boshlanish vaqtidan keyin bo'lishi shart!"
            )

        if payload.prize_1st is not None:
            tournament.prize_1st = payload.prize_1st
        if payload.prize_2nd is not None:
            tournament.prize_2nd = payload.prize_2nd
        if payload.prize_3rd is not None:
            tournament.prize_3rd = payload.prize_3rd

        if payload.is_active is not None:
            tournament.is_active = payload.is_active
            tournament.status = "active" if payload.is_active else "paused"

        tournament.updated_at = datetime.utcnow()
        await db.commit()
        await db.refresh(tournament)

        try:
            from app.api.v1.endpoints.users import invalidate_leaderboard_cache
            invalidate_leaderboard_cache()
        except Exception:
            pass

        # Synchronize event cards for the new tournament
        try:
            from app.services.event_cards_service import event_cards_service
            await event_cards_service.get_active_event_cards(db)
            await event_cards_service.sync_active_cards_to_system_config(db)
        except Exception as e:
            logger.warning(f"Failed to auto-sync event cards on tournament start: {e}")

        await log_admin_action(
            db,
            action="UPDATE_TOURNAMENT_SETTINGS",
            target=f"Tournament #{tournament.number} ({tournament.name})",
            details=(
                f"Boshlanish: {old_start} -> {tournament.start_date}, "
                f"Tugash: {old_end} -> {tournament.end_date}, "
                f"Sovrinlar: 🥇 {tournament.prize_1st} | 🥈 {tournament.prize_2nd} | 🥉 {tournament.prize_3rd}"
            ),
            admin_id=admin_id,
            admin_name=admin_name
        )

        return tournament

    @staticmethod
    async def update_duration(
        db: AsyncSession,
        tournament_id: int,
        payload: TournamentUpdateDurationRequest,
        admin_id: int,
        admin_name: str
    ) -> Season:
        """Backward compatibility method for adjusting tournament duration."""
        return await TournamentService.update_settings(db, tournament_id, payload, admin_id, admin_name)

    @staticmethod
    async def pause_tournament(
        db: AsyncSession,
        tournament_id: int,
        admin_id: int,
        admin_name: str
    ) -> Season:
        """Pause active tournament without resetting coins or deleting data."""
        tournament = await db.get(Season, tournament_id)
        if not tournament:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Musobaqa topilmadi")

        tournament.is_active = False
        tournament.status = "paused"
        tournament.updated_at = datetime.utcnow()
        await db.commit()
        await db.refresh(tournament)

        try:
            from app.api.v1.endpoints.users import invalidate_leaderboard_cache
            invalidate_leaderboard_cache()
        except Exception:
            pass

        # Synchronize event cards for the new tournament
        try:
            from app.services.event_cards_service import event_cards_service
            await event_cards_service.get_active_event_cards(db)
            await event_cards_service.sync_active_cards_to_system_config(db)
        except Exception as e:
            logger.warning(f"Failed to auto-sync event cards on tournament start: {e}")

        await log_admin_action(
            db,
            action="PAUSE_TOURNAMENT",
            target=f"Tournament #{tournament.number} ({tournament.name})",
            details="Musobaqa vaqtincha to'xtatildi (pauza)",
            admin_id=admin_id,
            admin_name=admin_name
        )

        return tournament

    @staticmethod
    async def resume_tournament(
        db: AsyncSession,
        tournament_id: int,
        admin_id: int,
        admin_name: str
    ) -> Season:
        """Resume paused tournament, ensuring only one tournament is active."""
        tournament = await db.get(Season, tournament_id)
        if not tournament:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Musobaqa topilmadi")

        # Deactivate any other active tournaments
        await db.execute(update(Season).where(Season.id != tournament_id).values(is_active=False))

        tournament.is_active = True
        tournament.status = "active"
        tournament.updated_at = datetime.utcnow()
        await db.commit()
        await db.refresh(tournament)

        try:
            from app.api.v1.endpoints.users import invalidate_leaderboard_cache
            invalidate_leaderboard_cache()
        except Exception:
            pass

        # Synchronize event cards for the new tournament
        try:
            from app.services.event_cards_service import event_cards_service
            await event_cards_service.get_active_event_cards(db)
            await event_cards_service.sync_active_cards_to_system_config(db)
        except Exception as e:
            logger.warning(f"Failed to auto-sync event cards on tournament start: {e}")

        await log_admin_action(
            db,
            action="RESUME_TOURNAMENT",
            target=f"Tournament #{tournament.number} ({tournament.name})",
            details="Musobaqa qayta faollashtirildi",
            admin_id=admin_id,
            admin_name=admin_name
        )

        return tournament

    @staticmethod
    async def update_prizes(
        db: AsyncSession,
        tournament_id: int,
        payload: TournamentUpdatePrizesRequest,
        admin_id: int,
        admin_name: str
    ) -> Season:
        """Update top 3 rewards for the tournament."""
        tournament = await db.get(Season, tournament_id)
        if not tournament:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Musobaqa topilmadi")

        if payload.prize_1st is not None:
            tournament.prize_1st = payload.prize_1st
        if payload.prize_2nd is not None:
            tournament.prize_2nd = payload.prize_2nd
        if payload.prize_3rd is not None:
            tournament.prize_3rd = payload.prize_3rd

        tournament.updated_at = datetime.utcnow()
        await db.commit()
        await db.refresh(tournament)

        await log_admin_action(
            db,
            action="UPDATE_TOURNAMENT_PRIZES",
            target=f"Tournament #{tournament.number} ({tournament.name})",
            details=f"Sovrinlar yangilandi: 1st: {tournament.prize_1st}, 2nd: {tournament.prize_2nd}, 3rd: {tournament.prize_3rd}",
            admin_id=admin_id,
            admin_name=admin_name
        )

        return tournament

    @staticmethod
    async def finalize_tournament(
        db: AsyncSession,
        tournament_id: int,
        payload: TournamentFinalizeRequest,
        admin_id: int,
        admin_name: str
    ) -> Tuple[Season, Optional[Season], int]:
        """
        Finalize tournament in one atomic transaction:
        1. Snapshot final rankings with prizes for real human players.
        2. Archive tournament.
        3. Reset players' tournament coins to 0 (leaving lifetime_coins intact!).
        4. Optionally auto-start next tournament window.
        """
        # Concurrency safety: lock tournament row
        stmt_lock = select(Season).where(Season.id == tournament_id).with_for_update()
        res_lock = await db.execute(stmt_lock)
        tournament = res_lock.scalar_one_or_none()

        if not tournament:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Musobaqa topilmadi")

        if tournament.status == "archived":
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Ushbu musobaqa allaqachon arxivlangan!")

        # 1. Fetch all real human active players sorted by coins descending
        users_stmt = select(User).where(
            and_(User.is_banned == False, User.is_bot == False)
        ).order_by(User.coins.desc())
        users_res = await db.execute(users_stmt)
        users = users_res.scalars().all()

        total_collected = sum(int(u.coins or 0) for u in users)

        # 2. Record historical snapshot for every participant
        now = datetime.utcnow()
        snapshots_to_create = []

        for idx, u in enumerate(users):
            rank = idx + 1
            prize = None
            if rank == 1:
                prize = tournament.prize_1st or "1800 UC"
            elif rank == 2:
                prize = tournament.prize_2nd or "660 UC"
            elif rank == 3:
                prize = tournament.prize_3rd or "325 UC"

            snap = SeasonLeaderboardSnapshot(
                season_id=tournament.id,
                season_number=tournament.number,
                user_id=u.id,
                telegram_id=u.telegram_id,
                username=u.username,
                first_name=u.first_name,
                in_game_name=u.in_game_name,
                pubg_id=u.pubg_id,
                phone_number=u.phone_number,
                avatar_url=u.avatar_url,
                final_rank=rank,
                coins_collected=int(u.coins or 0),
                tournament_referrals=int(u.tournament_referrals or 0),
                total_referrals=int(u.referrals_count or 0),
                prize_won=prize,
                final_elo=float(u.coins or 0),
                matches_played=0,
                wins=0,
                losses=0,
                win_rate="0%",
                kd_ratio="0.00",
                created_at=now,
            )
            snapshots_to_create.append(snap)

        if snapshots_to_create:
            db.add_all(snapshots_to_create)

        # 3. Archive current tournament
        tournament.status = "archived"
        tournament.is_active = False
        tournament.total_participants = len(users)
        tournament.total_coins_collected = total_collected
        tournament.updated_at = now

        # 4. RESET users' competition coins to 0 for next tournament!
        # CRUCIAL: lifetime_coins is completely untouched!
        await db.execute(
            update(User).values(
                coins=0,
                tournament_referrals=0,
                updated_at=now
            )
        )

        # 5. Auto-start next tournament if requested
        next_tournament = None
        if payload.auto_start_next:
            next_tournament = Season(
                number=tournament.number + 1,
                name=f"Musobaqa #{tournament.number + 1}",
                theme_code="genesis",
                status="active",
                is_active=True,
                start_date=now,
                end_date=now + timedelta(days=payload.next_duration_days),
                prize_1st=payload.next_prize_1st,
                prize_2nd=payload.next_prize_2nd,
                prize_3rd=payload.next_prize_3rd,
                total_participants=0,
                total_coins_collected=0,
                total_coins_rewarded=0,
                total_matches=0,
                created_at=now,
                updated_at=now,
            )
            db.add(next_tournament)

        await db.commit()
        await db.refresh(tournament)
        if next_tournament:
            await db.refresh(next_tournament)

        # Clear cached rankings
        try:
            from app.api.v1.endpoints.users import invalidate_leaderboard_cache
            invalidate_leaderboard_cache()
        except Exception:
            pass

        # Synchronize event cards for the new tournament
        try:
            from app.services.event_cards_service import event_cards_service
            await event_cards_service.get_active_event_cards(db)
            await event_cards_service.sync_active_cards_to_system_config(db)
        except Exception as e:
            logger.warning(f"Failed to auto-sync event cards on tournament start: {e}")

        # 6. Audit logging
        await log_admin_action(
            db,
            action="FINALIZE_TOURNAMENT",
            target=f"Tournament #{tournament.number} ({tournament.name})",
            details=f"Musobaqa yakunlandi va arxivlandi! Ishtirokchilar: {len(users)}, Jami yig'ilgan tangalar: {total_collected:,} FXC. Foydalanuvchilar musobaqa tangalari 0 ga tushirildi (lifetime_coins saqlandi). Keyingi musobaqa ochildi: {bool(next_tournament)}",
            admin_id=admin_id,
            admin_name=admin_name
        )

        return tournament, next_tournament, len(users)

    @staticmethod
    async def get_tournament_archives(db: AsyncSession) -> List[TournamentArchiveListItem]:
        """Fetch all past completed tournaments with their top 3 winners."""
        stmt = select(Season).where(Season.status == "archived").order_by(Season.number.desc())
        res = await db.execute(stmt)
        seasons = res.scalars().all()

        archives = []
        for s in seasons:
            # Query top 3 snapshots
            top_stmt = select(SeasonLeaderboardSnapshot).where(
                and_(SeasonLeaderboardSnapshot.season_id == s.id, SeasonLeaderboardSnapshot.final_rank <= 3)
            ).order_by(SeasonLeaderboardSnapshot.final_rank.asc())
            top_res = await db.execute(top_stmt)
            top_snaps = top_res.scalars().all()

            winners = [
                TournamentWinnerItem(
                    rank=snap.final_rank,
                    user_id=snap.user_id,
                    telegram_id=snap.telegram_id,
                    username=snap.username,
                    first_name=snap.first_name,
                    pubg_id=snap.pubg_id,
                    coins_collected=snap.coins_collected,
                    prize_won=snap.prize_won
                )
                for snap in top_snaps
            ]

            archives.append(
                TournamentArchiveListItem(
                    id=s.id,
                    number=s.number,
                    name=s.name,
                    status=s.status,
                    start_date=s.start_date,
                    end_date=s.end_date,
                    total_participants=s.total_participants,
                    total_coins_collected=s.total_coins_collected,
                    prize_1st=s.prize_1st,
                    prize_2nd=s.prize_2nd,
                    prize_3rd=s.prize_3rd,
                    top_winners=winners
                )
            )

        return archives

    @staticmethod
    async def get_archive_leaderboard(
        db: AsyncSession,
        tournament_id: int,
        limit: int = 100,
        offset: int = 0
    ) -> Tuple[List[SeasonLeaderboardSnapshot], int]:
        """Fetch paginated snapshots for an archived tournament."""
        stmt = select(SeasonLeaderboardSnapshot).where(
            SeasonLeaderboardSnapshot.season_id == tournament_id
        ).order_by(SeasonLeaderboardSnapshot.final_rank.asc()).limit(limit).offset(offset)
        res = await db.execute(stmt)
        snapshots = res.scalars().all()

        count_stmt = select(func.count(SeasonLeaderboardSnapshot.id)).where(
            SeasonLeaderboardSnapshot.season_id == tournament_id
        )
        total_count = (await db.execute(count_stmt)).scalar_one() or 0

        return snapshots, total_count

    @staticmethod
    async def export_archive_excel(
        db: AsyncSession,
        tournament_id: int
    ) -> Tuple[str, io.BytesIO]:
        """Generate and export a styled Excel file containing full archive standings."""
        tournament = await db.get(Season, tournament_id)
        if not tournament:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Musobaqa topilmadi")

        stmt = select(SeasonLeaderboardSnapshot).where(
            SeasonLeaderboardSnapshot.season_id == tournament_id
        ).order_by(SeasonLeaderboardSnapshot.final_rank.asc())
        res = await db.execute(stmt)
        snapshots = res.scalars().all()

        excel_bytes = ExcelExportService.generate_tournament_archive_excel(tournament, snapshots)
        safe_name = f"FX_Arena_Musobaqa_{tournament.number}_Natijalari_{datetime.utcnow().strftime('%Y%m%d')}.xlsx"
        return safe_name, excel_bytes


tournament_service = TournamentService()
