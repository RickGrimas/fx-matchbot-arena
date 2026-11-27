from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, ConfigDict, Field


class TournamentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    number: int
    name: str
    theme_code: Optional[str] = "genesis"
    status: str  # "active", "draft", "archived"
    is_active: bool
    start_date: datetime
    end_date: datetime
    time_remaining_seconds: int = 0
    prize_1st: Optional[str] = "1800 UC"
    prize_2nd: Optional[str] = "660 UC"
    prize_3rd: Optional[str] = "325 UC"
    total_participants: int = 0
    total_coins_collected: int = 0


class TournamentStartRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=128, description="Musobaqa nomi")
    start_date: Optional[datetime] = Field(None, description="Boshlanish vaqti (ISO format)")
    end_date: Optional[datetime] = Field(None, description="Tugash vaqti (ISO format)")
    duration_days: Optional[int] = Field(14, ge=1, le=180, description="Musobaqa davomiyligi (kun)")
    prize_1st: str = Field("1800 UC", max_length=128, description="1-o'rin sovrini")
    prize_2nd: str = Field("660 UC", max_length=128, description="2-o'rin sovrini")
    prize_3rd: str = Field("325 UC", max_length=128, description="3-o'rin sovrini")
    reset_coins: bool = Field(False, description="Mavjud foydalanuvchilar musobaqa tangalarini 0 ga tushirish")


class TournamentUpdateSettingsRequest(BaseModel):
    name: Optional[str] = Field(None, min_length=2, max_length=128, description="Musobaqa nomi")
    start_date: Optional[datetime] = Field(None, description="Boshlanish vaqti (ISO format)")
    end_date: Optional[datetime] = Field(None, description="Aniq tugash vaqti (ISO format)")
    add_days: Optional[int] = Field(None, ge=-60, le=180, description="Mavjud muddatga qo'shiladigan/ayriladigan kunlar")
    add_hours: Optional[int] = Field(None, ge=-720, le=720, description="Mavjud muddatga qo'shiladigan/ayriladigan soatlar")
    prize_1st: Optional[str] = Field(None, max_length=128, description="1-o'rin sovrini (masalan: 1800 UC)")
    prize_2nd: Optional[str] = Field(None, max_length=128, description="2-o'rin sovrini (masalan: 660 UC)")
    prize_3rd: Optional[str] = Field(None, max_length=128, description="3-o'rin sovrini (masalan: 325 UC)")
    is_active: Optional[bool] = Field(None, description="Faol/Pauza holati")


class TournamentUpdateDurationRequest(TournamentUpdateSettingsRequest):
    """Backward compatibility alias for updating duration."""
    pass


class TournamentUpdatePrizesRequest(BaseModel):
    prize_1st: Optional[str] = Field(None, max_length=128, description="1-o'rin sovrini (masalan: 1800 UC)")
    prize_2nd: Optional[str] = Field(None, max_length=128, description="2-o'rin sovrini (masalan: 660 UC)")
    prize_3rd: Optional[str] = Field(None, max_length=128, description="3-o'rin sovrini (masalan: 325 UC)")


class TournamentFinalizeRequest(BaseModel):
    auto_start_next: bool = Field(True, description="Avtomatik tarzda keyingi yangi musobaqani ochish")
    next_duration_days: int = Field(14, ge=1, le=90, description="Keyingi musobaqa davomiyligi")
    next_prize_1st: str = Field("1800 UC", max_length=128)
    next_prize_2nd: str = Field("660 UC", max_length=128)
    next_prize_3rd: str = Field("325 UC", max_length=128)


class TournamentWinnerItem(BaseModel):
    rank: int
    user_id: int
    telegram_id: int
    username: Optional[str] = None
    first_name: Optional[str] = None
    pubg_id: Optional[str] = None
    coins_collected: int = 0
    prize_won: Optional[str] = None


class TournamentArchiveListItem(BaseModel):
    id: int
    number: int
    name: str
    status: str
    start_date: datetime
    end_date: datetime
    total_participants: int
    total_coins_collected: int
    prize_1st: Optional[str] = None
    prize_2nd: Optional[str] = None
    prize_3rd: Optional[str] = None
    top_winners: List[TournamentWinnerItem] = []


class TournamentLeaderboardSnapshotItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    final_rank: int
    user_id: int
    telegram_id: int
    username: Optional[str] = None
    first_name: Optional[str] = None
    pubg_id: Optional[str] = None
    phone_number: Optional[str] = None
    avatar_url: Optional[str] = None
    coins_collected: int = 0
    tournament_referrals: int = 0
    total_referrals: int = 0
    prize_won: Optional[str] = None
    created_at: datetime
