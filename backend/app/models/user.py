from datetime import datetime, timezone
from sqlalchemy import BigInteger, String, Integer, Float, Boolean, DateTime, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        Index("ix_users_leaderboard", "is_banned", "is_bot", "coins"),
        Index("ix_users_elo", "is_banned", "is_bot", "elo_rating"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True, nullable=False)
    username: Mapped[str | None] = mapped_column(String(64), nullable=True)
    
    language: Mapped[str] = mapped_column(String(10), default="uz", nullable=False)
    
    # Onboarding details
    phone_number: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    pubg_id: Mapped[str | None] = mapped_column(String(32), nullable=True, index=True)
    in_game_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    first_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    bio: Mapped[str | None] = mapped_column(String(300), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String, nullable=True)
    server: Mapped[str] = mapped_column(String(32), default="Yevropa")
    device: Mapped[str] = mapped_column(String(32), default="Telefon")
    play_style: Mapped[str] = mapped_column(String(32), default="Assaulter")

    # ELO & Stats (Overall)
    elo_rating: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    matches_played: Mapped[int] = mapped_column(Integer, default=0)
    wins: Mapped[int] = mapped_column(Integer, default=0)
    losses: Mapped[int] = mapped_column(Integer, default=0)

    # Weapon-Specific 10-ball Rating & Match Stats (M416 & M24)
    m416_elo: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    m416_matches: Mapped[int] = mapped_column(Integer, default=0)
    m416_wins: Mapped[int] = mapped_column(Integer, default=0)
    m416_losses: Mapped[int] = mapped_column(Integer, default=0)

    m24_elo: Mapped[float] = mapped_column(Float, default=0.0, index=True)
    m24_matches: Mapped[int] = mapped_column(Integer, default=0)
    m24_wins: Mapped[int] = mapped_column(Integer, default=0)
    m24_losses: Mapped[int] = mapped_column(Integer, default=0)

    # Weekly Penalty Tracking (4-infraction limit per week)
    weekly_penalties_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    weekly_penalties_reset_at: Mapped[datetime | None] = mapped_column(DateTime, default=None, nullable=True)

    # Monthly FPS Change Cooldown Tracking (1 change per month limit)
    fps_last_changed_at: Mapped[datetime | None] = mapped_column(DateTime, default=None, nullable=True)
    
    # Platform status
    role: Mapped[str] = mapped_column(String(16), default="user") # "user", "admin"
    is_banned: Mapped[bool] = mapped_column(Boolean, default=False)
    is_bot: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)
    
    # Currency & 3D Tapping System (FX Coins) & Spins
    coins: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    lifetime_coins: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # Cumulative lifetime coins for Profile
    tournament_referrals: Mapped[int] = mapped_column(Integer, default=0, nullable=False)  # Referrals in current tournament window
    bonus_spins: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    daily_spins_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    daily_spins_reset_at: Mapped[datetime | None] = mapped_column(DateTime, default=None, nullable=True)
    energy: Mapped[int] = mapped_column(Integer, default=3000, nullable=False)
    last_energy_updated_at: Mapped[datetime | None] = mapped_column(DateTime, default=datetime.utcnow, nullable=True)
    daily_taps_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    daily_taps_reset_at: Mapped[datetime | None] = mapped_column(DateTime, default=None, nullable=True)
    daily_refills_used: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # AI Tactical Coach Daily Limit (Max 5 queries per day)
    daily_coach_queries_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    daily_coach_queries_reset_at: Mapped[datetime | None] = mapped_column(DateTime, default=None, nullable=True)

    # Referral System Tracking & Earnings
    referred_by_id: Mapped[int | None] = mapped_column(BigInteger, index=True, nullable=True)
    referral_status: Mapped[str] = mapped_column(String(20), default="none", nullable=False)  # "none", "pending", "qualified"
    referral_rewarded: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    referrals_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    referral_coins_earned: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    referral_spins_earned: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    @property
    def fx_coins(self) -> int:
        return self.coins

    @fx_coins.setter
    def fx_coins(self, value: int):
        self.coins = value

    @property
    def matches_won(self) -> int:
        return self.wins

    @matches_won.setter
    def matches_won(self, value: int):
        self.wins = value

    def __repr__(self) -> str:
        return f"<User id={self.id} telegram_id={self.telegram_id} elo={self.elo_rating} coins={self.coins}>"
