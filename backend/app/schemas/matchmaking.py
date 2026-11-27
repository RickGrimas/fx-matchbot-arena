from datetime import datetime
from typing import Optional, Literal
from pydantic import BaseModel, ConfigDict, Field


class QueueJoinRequest(BaseModel):
    telegram_id: Optional[int] = None
    server: Optional[str] = "Yevropa"
    device: Optional[str] = "Telefon"
    weapon: Optional[str] = "M416"
    host_preference: Optional[str] = "any"  # "yes", "no", "any"


class QueueLeaveRequest(BaseModel):
    telegram_id: Optional[int] = None


class QueueStatusResponse(BaseModel):
    in_queue: bool
    status: Literal["idle", "searching", "matched"]
    queue_time_seconds: Optional[int] = 0
    match_id: Optional[int] = None
    message: Optional[str] = None


class MatchParticipant(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    telegram_id: int
    username: Optional[str] = None
    in_game_name: Optional[str] = None
    pubg_id: Optional[str] = None
    elo_rating: float = 0.0
    avatar_url: Optional[str] = None
    device: str = "Telefon"
    server: str = "Yevropa"


class MatchDetailResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    match_id: Optional[int] = None
    status: str  # "lobby", "in_progress", "verifying", "completed", "disputed", "expired", "cancelled"
    weapon: str = "M416"
    host: MatchParticipant
    guest: Optional[MatchParticipant] = None
    your_role: Optional[Literal["host", "guest", "spectator"]] = None
    is_host: bool = False
    
    room_code: Optional[str] = None
    verifier_code: Optional[str] = None
    
    expires_at: Optional[datetime] = None
    remaining_seconds: Optional[int] = 0
    
    host_score: Optional[int] = None
    guest_score: Optional[int] = None
    winner_id: Optional[int] = None
    
    is_afk_reported: bool = False
    dispute_reason: Optional[str] = None
    created_at: datetime


class RoomCodeUpdateRequest(BaseModel):
    telegram_id: Optional[int] = None
    room_code: str = Field(..., min_length=4, max_length=32, description="PUBG Mobile Room ID & Password")


class ScreenshotSubmitRequest(BaseModel):
    telegram_id: Optional[int] = None
    image_base64: Optional[str] = None
    image_url: Optional[str] = None
    bypass_timer: Optional[bool] = False
    expected_host_ign: Optional[str] = None
    expected_guest_ign: Optional[str] = None
    async_mode: Optional[bool] = False


class ReportAFKRequest(BaseModel):
    telegram_id: Optional[int] = None
    reason: Optional[str] = "Raqib xonaga kirmadi yoki aloqaga chiqmadi"


class ForfeitMatchRequest(BaseModel):
    telegram_id: Optional[int] = None


class MatchChatMessageRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=300)


