from typing import Any, Dict, List, Optional, Union
from pydantic import BaseModel, Field


class CardStatsSchema(BaseModel):
    atk: int = Field(default=90, ge=0, le=100)
    def_: int = Field(default=90, ge=0, le=100, alias="def")
    spd: int = Field(default=90, ge=0, le=100)

    class Config:
        populate_by_name = True


class AdminCardCoinLimitsUpdateRequest(BaseModel):
    base_level_coins: int = Field(default=2000, ge=1, description="Base coin limit (Level 1)")
    formula_mode: str = Field(default="exponential", description="'exponential' or 'manual'")
    custom_coin_limits: Dict[str, int] = Field(default_factory=dict, description="Custom coin limits per card ID")


class AdminCardCreateRequest(BaseModel):
    code: Optional[str] = Field(default=None, description="e.g. FX-26")
    rarity: str = Field(default="standard", description="'standard' | 'mythic' | 'gold' | 'epic'")
    rating: Optional[int] = Field(default=95, ge=1, le=100)
    stage: Optional[str] = Field(default="I", description="'I', 'II', 'III'")
    name: Union[Dict[str, str], str] = Field(description="Card name in 3 languages (uz, ru, en) or string")
    subtitle: Optional[Union[Dict[str, str], str]] = Field(default="", description="Card subtitle in 3 languages or string")
    weaponTag: Optional[str] = Field(default="", description="PUBG weapon tactical tag")
    emblemIcon: Optional[str] = Field(default="shield", description="Material icon name")
    ornament: Optional[str] = Field(default="", description="Visual ornament key")
    image: Optional[str] = Field(default="/images/cards/card_default.png", description="Image URL or path")
    stats: Optional[Dict[str, int]] = Field(default_factory=lambda: {"atk": 90, "def": 90, "spd": 90})
    coin_limit: Optional[int] = Field(default=None, description="Unlock coin threshold")
    is_active: bool = Field(default=True, description="Card active status")


class AdminCardUpdateRequest(BaseModel):
    code: Optional[str] = None
    rarity: Optional[str] = None
    rating: Optional[int] = Field(default=None, ge=1, le=100)
    stage: Optional[str] = None
    name: Optional[Union[Dict[str, str], str]] = None
    subtitle: Optional[Union[Dict[str, str], str]] = None
    weaponTag: Optional[str] = None
    emblemIcon: Optional[str] = None
    ornament: Optional[str] = None
    image: Optional[str] = None
    stats: Optional[Dict[str, int]] = None
    coin_limit: Optional[int] = None
    is_active: Optional[bool] = None


class CardConfigStatsSummary(BaseModel):
    total_cards: int
    standard_count: int
    mythic_count: int
    gold_count: int = 0
    epic_count: int
    custom_count: int
    manual_limits_count: int


class AdminCardConfigResponse(BaseModel):
    base_level_coins: int
    formula_mode: str
    custom_coin_limits: Dict[str, int]
    custom_cards: List[Dict[str, Any]]
    all_cards: List[Dict[str, Any]]
    stats_summary: Dict[str, int]


class PlayerCardCatalogConfigResponse(BaseModel):
    base_level_coins: int
    formula_mode: str
    custom_coin_limits: Dict[str, int]
    custom_cards: List[Dict[str, Any]]
    total_cards: int
    all_cards: Optional[List[Dict[str, Any]]] = None


# --- Rigged Odds & Secret Stealth Schemas ---
class RiggedOddsItem(BaseModel):
    card_id: int
    code: str
    name: Any
    rarity: str
    drop_tier: str  # "high" | "medium" | "low" | "zero"
    weight: float
    real_percentage: float
    is_quota_blocked: bool = False
    block_reason: Optional[str] = None
    dropped_count: int = 0
    card_quota: int = -1


class RiggedOddsMatrixResponse(BaseModel):
    cards: List[RiggedOddsItem]
    card_odds: Dict[str, str] = Field(default_factory=dict)
    active_period: str = "daily"
    tier_weights: Dict[str, float]
    total_active_weight: float
    summary: Dict[str, int]
    updated_at: Optional[str] = None


class PublicRiggedOddsResponse(BaseModel):
    odds_by_tier: Dict[str, List[int]]
    card_tiers: Dict[str, str]
    percentages: Dict[str, float]
    zero_odds_cards: List[int]
    total_cards: int


class UserVipStatusResponse(BaseModel):
    telegram_id: int
    is_vip: bool
    role: str
    vip_since: Optional[str] = None
    reason: Optional[str] = None


class CardDrawResponse(BaseModel):
    success: bool
    card_id: Optional[int] = None
    card: Optional[Dict[str, Any]] = None
    active_card_id: Optional[int] = None
    active_card_taps: int = 0
    current_level: int = 1
    unlocked_card_ids: List[int] = Field(default_factory=list)
    is_targeted_drop: bool = False
    message: Optional[str] = None


class CardPickRequest(BaseModel):
    slot_index: int = Field(default=0, ge=0, le=24, description="Chosen card slot index 0..24 in 25-card mystery grid")


class GrandPrizeInfo(BaseModel):
    reward_type: str = "gold_card_jackpot"
    reward_coins: int = 50000
    vip_granted: bool = True
    title: str = "OLTIN GOLD KARTA JACKPOT!"
    description: str = "Tabriklaymiz! Siz asosiy Gold Kartani (SHADOW AHR1) topdingiz va 50,000 FX Coin + VIP maqomini qo'lga kiritdingiz!"


class CardPickResponse(BaseModel):
    success: bool = True
    slot_index: int = 0
    picked_card: Dict[str, Any] = Field(default_factory=dict)
    all_slots: List[Dict[str, Any]] = Field(default_factory=list)
    is_gold_jackpot: bool = False
    grand_prize: Optional[GrandPrizeInfo] = None
    card_tap_countdown: int = 1000
    card_picks_available: int = 0
    coins_deducted: int = 0
    user_coins: Optional[int] = None
    unlocked_card_ids: List[int] = Field(default_factory=list)
    card_stars: Dict[str, int] = Field(default_factory=dict)
    card_counts: Dict[str, int] = Field(default_factory=dict)
    gold_card_won: bool = False
    is_duplicate: bool = False
    cashback_coins: int = 0
    pity_triggered: Optional[str] = None
    message: Optional[str] = None


class BuyPicksRequest(BaseModel):
    picks_count: int = Field(default=1, ge=1, le=100)


class BuyPicksResponse(BaseModel):
    success: bool = True
    picks_added: int = 0
    card_picks_available: int = 0
    coins_deducted: int = 0
    remaining_coins: int = 0
    message: str = ""


# --- Card Drop Multi-Tier Limits Schemas ---
class DropLimitQuota(BaseModel):
    daily: int = Field(default=-1, description="-1 = unlimited, 0 = blocked (0 drops), >0 = max drops")
    weekly: int = Field(default=-1)
    monthly: int = Field(default=-1)
    enabled: bool = True


class CardDropLimitsUpdateRequest(BaseModel):
    active_period: Optional[str] = Field(default=None, description="'daily' | 'weekly' | 'monthly'")
    rarity_limits: Optional[Dict[str, DropLimitQuota]] = None
    card_limits: Optional[Dict[str, DropLimitQuota]] = None
    pity_config: Optional[Dict[str, Any]] = None
    duplicate_cashback: Optional[Dict[str, Any]] = None


class CardDropLimitsTelemetryResponse(BaseModel):
    success: bool = True
    active_period: str = "daily"
    limits: Dict[str, Any]
    counters: Dict[str, Any]
    tashkent_time: str
    time_until_midnight: str
    summary_badges: Dict[str, Any] = Field(default_factory=dict)
    updated_at: Optional[str] = None


# --- Gold Card Tournament Reward Schemas ---
class GoldCardRewardConfig(BaseModel):
    card_id: int = Field(default=20, ge=1, le=100, description="Gold Card ID (typically 20)")
    reward_coins: int = Field(default=50000, ge=0, description="Coins awarded upon picking gold card")
    reward_uc: int = Field(default=0, ge=0, description="Optional UC awarded upon picking gold card")
    vip_granted: bool = Field(default=True, description="Whether picking gold card grants VIP status")
    title: str = Field(default="OLTIN GOLD KARTA JACKPOT!", description="Jackpot title")
    description: str = Field(
        default="Tabriklaymiz! Siz joriy musobaqaning asosiy Gold kartasini ochdingiz va maxsus sovrinlarni qo'lga kiritdingiz!",
        description="Jackpot description"
    )
    season_number: Optional[int] = Field(default=None, description="Associated tournament season number")
    card_name: Optional[str] = Field(default=None, description="Gold card name")
    card_image: Optional[str] = Field(default=None, description="Gold card image")
    extra_note: Optional[str] = Field(default=None, description="Human readable summary e.g. '50,000 FXC + VIP Maqomi'")



