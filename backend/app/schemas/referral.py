from datetime import datetime
from typing import List, Optional, Literal
from pydantic import BaseModel, Field, field_validator


class ReferralSettingsSchema(BaseModel):
    is_enabled: bool = True
    base_reward_coins: int = Field(default=1000, ge=0, le=1000000)
    base_reward_spins: int = Field(default=0, ge=0, le=100)
    welcome_bonus_coins: int = Field(default=0, ge=0, le=1000000)
    welcome_bonus_spins: int = Field(default=0, ge=0, le=50)
    math_mode: Literal["linear", "progressive", "tiered_rank"] = "linear"
    milestones: List[int] = Field(default_factory=lambda: [3, 5, 10, 25, 50, 100])
    share_text_uz: str = (
        "🎮 FX ARENA — PUBG Mobile o'yinchilari uchun Tap-to-Earn, 25 talik Gacha kartalar va Spin o'yini!\n\n"
        "👇 Mening taklif havolam orqali qo'shiling va boshlang'ich bonus oling:"
    )
    share_text_ru: str = (
        "🎮 FX ARENA — игра Tap-to-Earn, коллекция из 25 карт PUBG и колесо удачи!\n\n"
        "👇 Присоединяйтесь по моей ссылке и получите стартовый бонус:"
    )
    share_text_en: str = (
        "🎮 FX ARENA — Tap-to-Earn, 25 collectible PUBG Gacha cards, and Lucky Spin arena!\n\n"
        "👇 Join via my invite link to claim your starter bonus:"
    )
    bot_username: str = ""

    @field_validator("milestones")
    @classmethod
    def validate_milestones(cls, value: List[int]) -> List[int]:
        cleaned = sorted({int(v) for v in value if int(v) > 0})
        if not cleaned:
            return [3, 5, 10, 25, 50, 100]
        return cleaned[:12]

    @field_validator("bot_username")
    @classmethod
    def clean_bot_username(cls, value: str) -> str:
        return (value or "").strip().lstrip("@")


class ReferralMilestoneItem(BaseModel):
    step_index: int
    target_count: int
    title_uz: str
    title_ru: str
    title_en: str
    multiplier: float
    reward_coins: int
    reward_spins: int
    status: Literal["locked", "claimable", "claimed"]
    claimed_at: Optional[datetime] = None


class ReferralRankInfo(BaseModel):
    rank_id: str
    title_uz: str
    title_ru: str
    title_en: str
    badge_emoji: str
    min_referrals: int
    next_min_referrals: Optional[int] = None
    rate_multiplier: float
    per_invite_coins: int
    per_invite_spins: int


class ReferredFriendItem(BaseModel):
    id: int
    telegram_id: int
    display_name: str
    username: Optional[str] = None
    avatar_url: Optional[str] = None
    status: str
    rewarded: bool
    joined_at: Optional[datetime] = None


class UserReferralOverviewResponse(BaseModel):
    is_enabled: bool
    referral_code: str
    bot_referral_link: str
    webapp_referral_link: str
    share_text_uz: str
    share_text_ru: str
    share_text_en: str
    math_mode: str
    base_reward_coins: int
    base_reward_spins: int
    welcome_bonus_coins: int
    welcome_bonus_spins: int
    referrals_count: int
    pending_referrals_count: int
    referral_coins_earned: int
    referral_spins_earned: int
    claimable_milestones_count: int
    current_rank: ReferralRankInfo
    milestones: List[ReferralMilestoneItem]
    invited_friends: List[ReferredFriendItem]


class MilestoneClaimResponse(BaseModel):
    status: str = "success"
    milestone_target: int
    reward_coins: int
    reward_spins: int
    new_coins_balance: int
    new_spins_balance: int
    message: str
