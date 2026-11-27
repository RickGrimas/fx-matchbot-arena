import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import log_admin_action, require_permission
from app.db.session import get_db
from app.models.admin_user import AdminUser
from app.schemas.event_cards import (
    EventCardDraftUpdateRequest,
    EventCardItemResponse,
    EventCardReprintRequest,
    EventCardsRolloverRequest,
    EventCardsStagingSummaryResponse,
)
from app.services.event_cards_service import event_cards_service

logger = logging.getLogger("fxtdm.admin_event_cards")

router = APIRouter()


def _get_client_ip(request: Request) -> Optional[str]:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


# 1. Summary & Staging Telemetry
@router.get("/summary", response_model=EventCardsStagingSummaryResponse)
async def get_staging_summary(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_cards")),
):
    """Get high-level summary of active, draft, and archived event cards."""
    return await event_cards_service.get_staging_summary(db)


# 2. Live Active Event Cards
@router.get("/active", response_model=List[EventCardItemResponse])
async def get_active_event_cards(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_cards")),
):
    """Retrieve 25 active cards currently live in tournament / Mystery Grid."""
    cards = await event_cards_service.get_active_event_cards(db)
    return cards


# 3. Next Event Draft Cards
@router.get("/draft", response_model=List[EventCardItemResponse])
async def get_draft_event_cards(
    season_number: Optional[int] = Query(None, description="Draft season number (defaults to next season)"),
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_cards")),
):
    """Retrieve or pre-initialize 25 draft cards prepared for upcoming tournament."""
    draft_cards = await event_cards_service.get_or_create_draft_cards(db, target_season_number=season_number)
    return draft_cards


# 4. Initialize / Reset Next Event Draft from Active
@router.post("/draft/init", response_model=List[EventCardItemResponse])
async def init_draft_cards(
    request: Request,
    season_number: Optional[int] = Query(None),
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_cards")),
):
    """Explicitly re-clone current active cards into draft pool for upcoming tournament."""
    admin_name = admin.full_name or admin.username or f"admin_{admin.id}"
    draft_cards = await event_cards_service.get_or_create_draft_cards(db, target_season_number=season_number)

    await log_admin_action(
        db,
        action="INIT_EVENT_CARDS_DRAFT",
        target=f"Season Draft Cards ({len(draft_cards)})",
        details="Kelgusi musobaqa qoralama kartalari initsializatsiya qilindi",
        admin_id=admin.id,
        admin_name=admin_name,
        ip_address=_get_client_ip(request)
    )
    return draft_cards


# 5. Edit Draft Card
@router.put("/draft/{card_id}", response_model=EventCardItemResponse)
async def update_draft_card(
    card_id: int,
    data: EventCardDraftUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_cards")),
):
    """Edit draft card properties (name, code, image, rarity, tier, cost, slot)."""
    admin_name = admin.full_name or admin.username or f"admin_{admin.id}"
    try:
        updated = await event_cards_service.update_draft_card(
            db=db,
            card_id=card_id,
            payload=data.model_dump(exclude_none=True),
            admin_name=admin_name
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))

    await log_admin_action(
        db,
        action="UPDATE_DRAFT_CARD",
        target=f"Draft Card #{card_id} ({updated.get('code')})",
        details=f"Qoralama karta tahrirlandi: {updated.get('name_uz')}",
        admin_id=admin.id,
        admin_name=admin_name,
        ip_address=_get_client_ip(request)
    )
    return updated


# 6. Reprint / Clone Past Archived Card to Draft Slot
@router.post("/draft/reprint", response_model=EventCardItemResponse)
async def reprint_card_to_draft(
    data: EventCardReprintRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_cards")),
):
    """Clone / reprint an archived card into upcoming event draft slot 1..25."""
    admin_name = admin.full_name or admin.username or f"admin_{admin.id}"
    try:
        reprinted = await event_cards_service.reprint_card_to_draft(
            db=db,
            source_card_id=data.source_card_id,
            target_grid_position=data.target_grid_position,
            target_season_number=data.target_season_number,
            admin_name=admin_name
        )
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    await log_admin_action(
        db,
        action="REPRINT_CARD_TO_DRAFT",
        target=f"Source Card #{data.source_card_id} -> Slot #{data.target_grid_position}",
        details=f"Karta muvaffaqiyatli qoralamaga ko'chirildi: {reprinted.get('name_uz')}",
        admin_id=admin.id,
        admin_name=admin_name,
        ip_address=_get_client_ip(request)
    )
    return reprinted


# 7. Archived Cards Explorer
@router.get("/archive", response_model=List[EventCardItemResponse])
async def get_archived_cards(
    season_number: Optional[int] = Query(None, description="Filter by past season number"),
    rarity: Optional[str] = Query(None, description="Filter by rarity: standard, mythic, epic, gold"),
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_cards")),
):
    """Browse historical archive of past event cards."""
    return await event_cards_service.get_archived_cards_catalog(
        db=db,
        season_number=season_number,
        rarity=rarity
    )


# 8. Event Cards Rollover (Activate Draft)
@router.post("/rollover")
async def execute_cards_rollover(
    data: EventCardsRolloverRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_cards")),
):
    """
    Execute atomic event rollover:
    - Current active cards become archived
    - Draft cards become live in Mystery Grid / TMA
    - Next draft pool is pre-initialized
    """
    if not data.confirm:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Rollover tasdiqlanmadi (confirm=True bo'lishi shart).")

    admin_name = admin.full_name or admin.username or f"admin_{admin.id}"
    res = await event_cards_service.rollover_to_next_season(
        db=db,
        admin_name=admin_name,
        auto_seed_next_draft=data.auto_seed_next_draft
    )

    await log_admin_action(
        db,
        action="EVENT_CARDS_ROLLOVER",
        target=f"Activated Season #{res.get('activated_season_number')}",
        details=f"Yangi musobaqa kartalari rasman aktivlashtirildi. Jami {res.get('activated_cards_count')} ta karta.",
        admin_id=admin.id,
        admin_name=admin_name,
        ip_address=_get_client_ip(request)
    )
    return res
