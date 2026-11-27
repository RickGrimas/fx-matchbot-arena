from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, model_validator


class TelegramAuthRequest(BaseModel):
    init_data: str | None = None
    telegram_id: int | None = None
    username: str | None = None
    start_param: str | None = None
    force_fresh: bool = False


class UserOnboardingRequest(BaseModel):
    telegram_id: int | None = None
    pubg_id: str = Field(..., min_length=5, max_length=32, description="PUBG Mobile ID")
    in_game_name: str = Field(..., min_length=2, max_length=64, description="In-Game Nickname")
    server: str = Field(default="Yevropa", description="Game Server: Yevropa, Yaqin Sharq, Osiyo")
    device: str = Field(default="Telefon", description="Device: Telefon, Planshet")
    play_style: str = Field(default="Assaulter", description="Style: Assaulter, Sniper, Support")


class UserUpdateRequest(BaseModel):
    phone_number: str | None = None
    pubg_id: str | None = None
    in_game_name: str | None = None
    first_name: str | None = None
    bio: str | None = None
    avatar_url: str | None = None
    server: str | None = None
    device: str | None = None
    play_style: str | None = None
    language: str | None = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    telegram_id: int
    username: str | None = None
    first_name: str | None = None
    phone_number: str | None = None
    bio: str | None = None
    avatar_url: str | None = None
    language: str = "uz"
    pubg_id: str | None = None
    in_game_name: str | None = None
    server: str = "Yevropa"
    device: str = "Telefon"
    fps: str | None = None
    play_style: str = "Assaulter"
    elo_rating: float = 0.0
    matches_played: int = 0
    wins: int = 0
    losses: int = 0

    # Weapon-Specific Stats
    m416_elo: float = 0.0
    m416_matches: int = 0
    m416_wins: int = 0
    m416_losses: int = 0

    m24_elo: float = 0.0
    m24_matches: int = 0
    m24_wins: int = 0
    m24_losses: int = 0
    role: str = "user"
    is_banned: bool = False
    weekly_penalties_count: int = 0
    weekly_penalties_reset_at: datetime | None = None
    fps_last_changed_at: datetime | None = None
    coins: int = 0
    lifetime_coins: int = 0
    tournament_referrals: int = 0
    bonus_spins: int = 0
    daily_spins_count: int = 0
    energy: int = 3000
    daily_taps_count: int = 0
    daily_refills_used: int = 0
    referred_by_id: int | None = None
    referral_status: str = "none"
    referral_rewarded: bool = False
    referrals_count: int = 0
    referral_coins_earned: int = 0
    referral_spins_earned: int = 0
    created_at: datetime

    @model_validator(mode="after")
    def resolve_fps_and_device(self) -> "UserResponse":
        raw_dev = (self.device or "").strip()
        if "FPS" in raw_dev.upper():
            self.fps = raw_dev
        elif raw_dev.isdigit():
            self.fps = f"{raw_dev} FPS"
        elif not raw_dev or raw_dev in ("Telefon", "Planshet"):
            self.fps = "90 FPS"
        else:
            self.fps = raw_dev

        if not self.device or self.device in ("Telefon", "Planshet") or self.device.isdigit():
            self.device = self.fps
        return self


class AuthResponse(UserResponse):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class LeaderboardUserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    rank: int = 1
    id: int
    telegram_id: int
    username: str | None = None
    first_name: str | None = None
    in_game_name: str | None = None
    avatar_url: str | None = None
    coins: int = 0
    server: str | None = "Yevropa"
    device: str | None = "90 FPS"
    fps: str | None = None
    is_bot: bool = False

    # Backward compatibility defaults
    elo_rating: float = 0.0
    matches_played: int = 0
    wins: int = 0
    losses: int = 0
    m416_elo: float = 0.0
    m416_matches: int = 0
    m416_wins: int = 0
    m416_losses: int = 0
    m24_elo: float = 0.0
    m24_matches: int = 0
    m24_wins: int = 0
    m24_losses: int = 0

    @model_validator(mode="after")
    def resolve_fps_and_device(self) -> "LeaderboardUserResponse":
        raw_dev = (self.device or "").strip()
        if "FPS" in raw_dev.upper():
            self.fps = raw_dev
        elif raw_dev.isdigit():
            self.fps = f"{raw_dev} FPS"
        elif not raw_dev or raw_dev in ("Telefon", "Planshet"):
            self.fps = "90 FPS"
        else:
            self.fps = raw_dev

        if not self.device or self.device in ("Telefon", "Planshet") or self.device.isdigit():
            self.device = self.fps

        if self.coins > 0 and self.elo_rating == 0.0:
            self.elo_rating = float(self.coins)
        return self
