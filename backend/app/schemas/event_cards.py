from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class EventCardItemResponse(BaseModel):
    id: int
    season_id: Optional[int] = None
    season_number: int = 1
    code: str
    name_uz: str
    name_ru: str
    name_en: str
    subtitle_uz: Optional[str] = None
    subtitle_ru: Optional[str] = None
    subtitle_en: Optional[str] = None
    rarity: str
    rating: int = 95
    stage: str = "I"
    image_url: str
    accent_hex: str = "#4ADE80"
    secondary_hex: str = "#22C55E"
    secondary_accent_hex: Optional[str] = None
    emblem_icon: Optional[str] = None
    weapon_tag: Optional[str] = None
    stats: Optional[Dict[str, Any]] = None
    drop_tier: str = "medium"
    coin_level_cost: int = 2000
    grid_position: Optional[int] = None
    status: str = "active"  # "draft" | "active" | "archived"
    is_active: bool = True
    original_card_id: Optional[int] = None
    times_reused: int = 0
    created_at: Optional[datetime] = None
    updated_at: Optional[datetime] = None


class EventCardDraftUpdateRequest(BaseModel):
    code: Optional[str] = None
    name_uz: Optional[str] = None
    name_ru: Optional[str] = None
    name_en: Optional[str] = None
    subtitle_uz: Optional[str] = None
    subtitle_ru: Optional[str] = None
    subtitle_en: Optional[str] = None
    rarity: Optional[str] = None
    rating: Optional[int] = None
    stage: Optional[str] = None
    image_url: Optional[str] = None
    accent_hex: Optional[str] = None
    secondary_hex: Optional[str] = None
    weapon_tag: Optional[str] = None
    drop_tier: Optional[str] = None
    coin_level_cost: Optional[int] = None
    grid_position: Optional[int] = None


class EventCardReprintRequest(BaseModel):
    source_card_id: int = Field(description="ID of card from archive or active pool to copy")
    target_grid_position: int = Field(ge=1, le=25, description="Slot 1..25 in draft grid to place this card")
    target_season_number: Optional[int] = None


class EventCardsStagingSummaryResponse(BaseModel):
    active_season_number: int = 1
    active_season_name: str = "Season 1"
    active_cards_count: int = 0
    draft_season_number: int = 2
    draft_season_name: str = "Season 2 Draft"
    draft_cards_count: int = 0
    is_draft_ready: bool = False
    archived_cards_count: int = 0
    total_seasons_count: int = 1


class EventCardsRolloverRequest(BaseModel):
    confirm: bool = True
    auto_seed_next_draft: bool = True
