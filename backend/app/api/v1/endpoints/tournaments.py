from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from typing import Optional, List

from app.db.session import get_db
from app.services.tournament_service import tournament_service
from app.schemas.tournament import TournamentResponse, TournamentArchiveListItem
from app.core.security import get_current_user
from app.models.user import User

router = APIRouter()


@router.get("/active", response_model=Optional[TournamentResponse])
async def get_active_tournament(
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(get_current_user)
):
    """
    Get currently active tournament info:
    Returns live countdown, prizes, name, and total coin metrics for Mini App HUD.
    """
    data = await tournament_service.get_active_tournament(db)
    if not data:
        return None
    return TournamentResponse(**data)


@router.get("/archives", response_model=List[TournamentArchiveListItem])
async def get_public_tournament_archives(
    db: AsyncSession = Depends(get_db),
    _current_user: User = Depends(get_current_user)
):
    """
    Get historical tournament hall of fame:
    Returns list of past tournaments with top 3 podium winners.
    """
    return await tournament_service.get_tournament_archives(db)
