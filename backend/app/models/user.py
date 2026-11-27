from datetime import datetime, timezone
from sqlalchemy import BigInteger, String, Integer, Float, Boolean, DateTime, Index
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        Index("ix_users_leaderboard", "is_banned", "is_bot", "coins"),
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

    def __repr__(self) -> str:
        return f"<User id={self.id} telegram_id={self.telegram_id} phone={self.phone_number} pubg_id={self.pubg_id} coins={self.coins} lifetime={self.lifetime_coins}>"
