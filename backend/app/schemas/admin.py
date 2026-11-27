from datetime import datetime
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


# --- Auth Schemas ---
class AdminLoginRequest(BaseModel):
    telegram_id: int
    password: str
    is_desktop: bool = False


class AdminOTPVerifyRequest(BaseModel):
    telegram_id: int
    otp_code: str
    temp_auth_token: Optional[str] = None


class AdminTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str  # "super_admin" or "sub_admin"
    access_level: str  # "standard" or "stealth_master"
    admin_id: int
    telegram_id: int
    username: Optional[str] = None
    full_name: Optional[str] = None
    permissions: List[str] = []
    requires_otp: bool = False
    otp_sent: bool = False
    dev_otp: Optional[str] = None


class AdminPermissionSchema(BaseModel):
    permission_key: str
    is_enabled: bool = True


class AdminProfileResponse(BaseModel):
    id: int
    telegram_id: int
    username: Optional[str] = None
    full_name: Optional[str] = None
    role: str
    permissions: List[str] = []
    created_at: datetime


# --- Sub-Admin Management Schemas ---
class SubAdminCreateRequest(BaseModel):
    telegram_id: int
    username: Optional[str] = None
    full_name: Optional[str] = None
    permissions: List[str] = Field(default_factory=list)


class SubAdminUpdateRequest(BaseModel):
    full_name: Optional[str] = None
    is_active: Optional[bool] = None
    permissions: Optional[List[str]] = None
    regenerate_password: Optional[bool] = False


class SubAdminResponse(BaseModel):
    id: int
    telegram_id: int
    username: Optional[str] = None
    full_name: Optional[str] = None
    role: str
    is_active: bool
    permissions: List[str]
    created_at: datetime
    last_login_at: Optional[datetime] = None
    generated_password: Optional[str] = None  # Returned only on creation or reset
    telegram_delivered: Optional[bool] = False
    delivery_note: Optional[str] = None


# --- System Settings Schemas ---
class SlideshowItem(BaseModel):
    id: str
    title: str
    badge: Optional[str] = None
    reward_text: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = None
    media_type: Optional[str] = "image"  # "image" or "video"
    video_url: Optional[str] = None
    video_duration: Optional[int] = 10   # duration in seconds
    button_text: Optional[str] = "JANGGA O'TISH ➔"
    button_action: Optional[str] = "duel"
    is_active: bool = True
    order: int = 0


class SlideshowUpdateRequest(BaseModel):
    slides: List[SlideshowItem]


class SystemRulesUpdateRequest(BaseModel):
    rules_uz: str
    rules_ru: str
    rules_en: str
    protocol_uz: Optional[str] = None
    protocol_ru: Optional[str] = None
    protocol_en: Optional[str] = None


class OnboardingQuestionOption(BaseModel):
    label: str
    value: str


class OnboardingQuestionItem(BaseModel):
    step: int
    title: Optional[str] = None
    title_uz: Optional[str] = None
    title_ru: Optional[str] = None
    title_en: Optional[str] = None
    field_name: str
    description: Optional[str] = None
    options: List[OnboardingQuestionOption] = []


class OnboardingSettingsUpdateRequest(BaseModel):
    questions: List[OnboardingQuestionItem]


# --- Dispute & Matches Schemas ---
class DisputeResolveRequest(BaseModel):
    match_id: int
    action: str  # "award_host", "award_guest", "void_match"
    resolution_note: Optional[str] = None
    award_points: Optional[float] = 5.0
    penalty_player_id: Optional[int] = None
    penalty_elo: Optional[float] = 0.0


class AdminAuditLogItemResponse(BaseModel):
    id: int
    admin_id: Optional[int] = None
    admin_name: Optional[str] = None
    action: str
    target: Optional[str] = None
    details: Optional[str] = None
    ip_address: Optional[str] = None
    created_at: datetime


class AILogItemResponse(BaseModel):
    id: int
    user_id: Optional[int] = None
    match_id: Optional[int] = None
    agent_type: str
    prompt_summary: Optional[str] = None
    response_summary: Optional[str] = None
    status: str
    created_at: datetime



# --- Rating Telemetry Schemas ---
class RatingTelemetryItem(BaseModel):
    user_id: int
    pubg_id: Optional[str] = None
    in_game_name: Optional[str] = None
    avatar_url: Optional[str] = None
    server: str
    current_elo: float
    elo_delta: float
    total_matches: int
    wins: int
    losses: int
    win_rate: float
    trend: str  # "gainer", "faller", "stable", "inactive"


# --- Spin Rewards & Catalog Schemas ---
class PrizeCatalogItemCreate(BaseModel):
    title: str
    reward_type: str = "ball"
    amount: float = 0.0
    tier: str = "normal"  # "normal" or "high"
    default_weight: float = 1.0
    daily_max_drop: int = 0
    icon_name: Optional[str] = "gift"
    color_hex: Optional[str] = "#00f0ff"
    is_active: bool = True


class PrizeCatalogItemUpdate(BaseModel):
    title: Optional[str] = None
    reward_type: Optional[str] = None
    amount: Optional[float] = None
    tier: Optional[str] = None
    default_weight: Optional[float] = None
    daily_max_drop: Optional[int] = None
    icon_name: Optional[str] = None
    color_hex: Optional[str] = None
    is_active: Optional[bool] = None


class PrizeCatalogItemResponse(BaseModel):
    id: int
    title: str
    reward_type: str
    amount: float
    tier: str = "normal"
    default_weight: float = 1.0
    daily_max_drop: int = 0
    icon_name: Optional[str] = None
    color_hex: Optional[str] = None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class SingleSectorUpdateRequest(BaseModel):
    title: Optional[str] = None
    reward_type: Optional[str] = None
    amount: Optional[float] = None
    tier: Optional[str] = None
    icon_name: Optional[str] = None
    color_hex: Optional[str] = None
    fake_percentage: Optional[float] = None
    probability_weight: Optional[float] = None
    daily_max_drop: Optional[int] = None
    is_active: Optional[bool] = None


class WheelRotationStatusResponse(BaseModel):
    last_rotation_time: Optional[str] = None
    last_rotation_date: Optional[str] = None
    next_rotation_in_seconds: int
    next_rotation_formatted: str
    next_rotation_human: str
    current_tashkent_time: str
    active_catalog_prizes_count: int
    total_catalog_prizes_count: int
    sectors_count: int


class DecoyRewardItemUpdate(BaseModel):
    slot_index: int
    title: Optional[str] = None
    reward_type: Optional[str] = None
    amount: Optional[float] = None
    fake_percentage: float
    icon_name: Optional[str] = None
    color_hex: Optional[str] = None


class DecoyMatrixUpdateRequest(BaseModel):
    rewards: List[DecoyRewardItemUpdate]


class DecoyRewardResponse(BaseModel):
    id: int
    slot_index: int
    title: str
    reward_type: str
    amount: float
    tier: str = "normal"
    fake_percentage: float
    icon_name: Optional[str] = None
    color_hex: Optional[str] = None


class SecretRewardItem(BaseModel):
    slot_index: int
    title: str
    reward_type: str
    amount: float
    tier: str = "normal"
    probability_weight: float
    daily_max_drop: int = -1
    weekly_max_drop: int = -1
    monthly_max_drop: int = -1
    is_active: bool = True
    icon_name: Optional[str] = None
    color_hex: Optional[str] = None


class SecretRewardMatrixUpdateRequest(BaseModel):
    rewards: List[SecretRewardItem]


class SecretRewardResponse(BaseModel):
    id: int
    slot_index: int
    title: str
    reward_type: str
    amount: float
    tier: str = "normal"
    probability_weight: float
    real_percentage: float
    daily_max_drop: int = -1
    current_day_drops: int = 0
    weekly_max_drop: int = -1
    current_week_drops: int = 0
    monthly_max_drop: int = -1
    current_month_drops: int = 0
    is_active: bool
    icon_name: Optional[str] = None
    color_hex: Optional[str] = None


# --- Bot & AI Schemas ---
class AIMasterSwitchRequest(BaseModel):
    deepseek_enabled: bool = True
    vision_enabled: bool = True
    deepseek_prompt_mode: str = "text"  # "text" or "file"
    deepseek_prompt_text: Optional[str] = None
    deepseek_file_path: Optional[str] = None
    deepseek_file_name: Optional[str] = None
    deepseek_file_size: Optional[int] = 0
    deepseek_file_content: Optional[str] = None
    deepseek_is_locked: bool = True
    vision_prompt_mode: str = "text"  # "text" or "file"
    vision_prompt_text: Optional[str] = None
    vision_file_path: Optional[str] = None
    vision_file_name: Optional[str] = None
    vision_file_size: Optional[int] = 0
    vision_file_content: Optional[str] = None
    vision_is_locked: bool = True


class BotMenuButtonItem(BaseModel):
    id: str
    text_uz: str
    text_ru: str
    text_en: str
    button_type: str  # "webapp", "action", "url"
    payload: Optional[str] = None
    row: int = 0
    is_active: bool = True


class BotMenuUpdateRequest(BaseModel):
    buttons: List[BotMenuButtonItem]


class BroadcastMessageRequest(BaseModel):
    text: str
    image_url: Optional[str] = None
    button_text: Optional[str] = None
    button_url: Optional[str] = None
    target_filter: Optional[str] = "all"  # "all", "active_today", "banned"


# --- Card Collection & Limits Schemas Re-export ---
from app.schemas.cards import (
    AdminCardCoinLimitsUpdateRequest,
    AdminCardCreateRequest,
    AdminCardUpdateRequest,
    AdminCardConfigResponse,
    CardConfigStatsSummary,
    PlayerCardCatalogConfigResponse,
    RiggedOddsItem,
    RiggedOddsMatrixResponse,
    PublicRiggedOddsResponse,
    UserVipStatusResponse,
    CardDrawResponse,
)


# --- Secret Stealth Cards Schemas ---
class SecretCardOddUpdateItem(BaseModel):
    card_id: int
    drop_tier: str = Field(description="'high' | 'medium' | 'low' | 'zero'")


class SecretCardOddsUpdateRequest(BaseModel):
    card_odds: Optional[Dict[str, str]] = None
    cards: Optional[List[SecretCardOddUpdateItem]] = None
    tier_weights: Optional[Dict[str, float]] = None


class SecretUserVipRequest(BaseModel):
    is_vip: bool
    reason: Optional[str] = "Admin VIP toggle"


class SecretForceUnlockRequest(BaseModel):
    all: bool = False
    unlock_all: Optional[bool] = None
    card_ids: Optional[List[int]] = None
    level: int = 1


class SecretTargetedDropRequest(BaseModel):
    force_card_id: Optional[int] = None


# --- Secret Room Super Admin & Security Schemas ---
class SuperAdminCreateRequest(BaseModel):
    telegram_id: int
    username: Optional[str] = None
    full_name: Optional[str] = None
    password: str
    confirm_password: str


class AdminChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str
    confirm_password: str


class StealthPasskeyUpdateRequest(BaseModel):
    current_passkey: str
    new_passkey: str
    confirm_passkey: str


class AdminForgotPasswordRequestOtp(BaseModel):
    telegram_id: int


class AdminForgotPasswordReset(BaseModel):
    telegram_id: int
    otp_code: str
    new_password: str
    confirm_password: str


class AdminUserItemResponse(BaseModel):
    id: int
    telegram_id: int
    username: Optional[str] = None
    full_name: Optional[str] = None
    role: str
    is_active: bool
    last_login_at: Optional[datetime] = None
    created_at: datetime


# --- Mandatory Channel Subscription Schemas ---
class ChannelItemSchema(BaseModel):
    id: Optional[str] = None
    title: str
    url: str
    channel_type: str = "telegram"  # "telegram" or "external"
    chat_id: Optional[str] = None
    is_active: bool = True


class MandatorySubscriptionUpdateRequest(BaseModel):
    is_enabled: bool = False
    instruction_text_uz: Optional[str] = None
    instruction_text_ru: Optional[str] = None
    instruction_text_en: Optional[str] = None
    not_joined_alert_uz: Optional[str] = None
    not_joined_alert_ru: Optional[str] = None
    not_joined_alert_en: Optional[str] = None
    waiting_timer_seconds: int = 10
    waiting_alert_uz: Optional[str] = None
    waiting_alert_ru: Optional[str] = None
    waiting_alert_en: Optional[str] = None
    channels: List[ChannelItemSchema] = []


class ChannelTestRequest(BaseModel):
    chat_id: Optional[str] = None
    url: Optional[str] = None




