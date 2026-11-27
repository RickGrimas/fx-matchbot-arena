from pydantic import BaseModel, Field
from typing import Optional, List, Literal


class AIChatMessage(BaseModel):
    role: Literal["system", "user", "assistant"]
    content: str


class AIChatRequest(BaseModel):
    telegram_id: int
    message: str
    language: Optional[str] = "uz"
    mode: Optional[str] = "referee"
    history: Optional[List[AIChatMessage]] = None


class AIChatResponse(BaseModel):
    response: str
    status: str = "success"
    agent: str = "deepseek_referee"
    daily_coach_queries_left: Optional[int] = None
    daily_coach_queries_max: Optional[int] = 5


class AICoachStatusResponse(BaseModel):
    daily_limit: int = 5
    queries_used: int = 0
    queries_left: int = 5
    is_unlimited: bool = False
    can_ask: bool = True


class VisionPlayerResult(BaseModel):
    name: Optional[str] = None
    kills: Optional[int] = None
    kd: Optional[float] = None
    is_winner: bool = False
    is_leaver: bool = False


class VisionVerifyRequest(BaseModel):
    match_id: int
    expected_verifier_code: Optional[str] = None
    image_base64: Optional[str] = None
    image_url: Optional[str] = None


class VisionVerifyResponse(BaseModel):
    is_pubg_screenshot: bool = False
    match_type: str = "full_match"  # "full_match", "surrender_domination", "unknown"
    timestamp_raw: Optional[str] = None
    timestamp_utc: Optional[str] = None
    timestamp_valid: bool = True
    early_completion_rejected: bool = False
    nickname_match_status: str = "matched"  # "matched", "partial", "mismatch"
    left_player: VisionPlayerResult = Field(default_factory=VisionPlayerResult)
    right_player: VisionPlayerResult = Field(default_factory=VisionPlayerResult)
    host_player: VisionPlayerResult = Field(default_factory=VisionPlayerResult)
    guest_player: VisionPlayerResult = Field(default_factory=VisionPlayerResult)
    winner: str = "undetermined"  # "host", "guest", "tie", "undetermined"
    tampering_detected: bool = False
    confidence_score: float = 0.0
    decision: str = "disputed"  # "verified", "disputed", "rejected"
    reason: str = ""
    verifier_code_found: bool = False
    detected_verifier_code: Optional[str] = None
    code_matches: bool = True
    match_id: Optional[int] = None
    match_status: Optional[str] = None
