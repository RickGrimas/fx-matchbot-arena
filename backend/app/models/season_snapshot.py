from datetime import datetime
from typing import Optional
from sqlalchemy import BigInteger, String, Integer, Float, Text, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class SeasonLeaderboardSnapshot(Base):
    """
    Immutable Historical Leaderboard Snapshot:
    Preserves final standings, peak scores, win rates, and awarded prizes
    when a season is finalized by the admin.
    """
    __tablename__ = "season_leaderboard_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    season_id: Mapped[int] = mapped_column(Integer, ForeignKey("seasons.id", ondelete="CASCADE"), index=True, nullable=False)
    season_number: Mapped[int] = mapped_column(Integer, index=True, nullable=False)

    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    telegram_id: Mapped[int] = mapped_column(BigInteger, index=True, nullable=False)
    username: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    first_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    in_game_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    pubg_id: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    phone_number: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    avatar_url: Mapped[Optional[str]] = mapped_column(String, nullable=True)

    # Frozen Final Stats & Tournament Results
    final_rank: Mapped[int] = mapped_column(Integer, nullable=False)  # #1, #2, #3...
    coins_collected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    tournament_referrals: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_referrals: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    prize_won: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    # Legacy fields preserved with default values for backwards compatibility
    final_elo: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    matches_played: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    wins: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    losses: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    win_rate: Mapped[str] = mapped_column(String(16), default="0%", nullable=False)
    kd_ratio: Mapped[str] = mapped_column(String(16), default="0.00", nullable=False)

    # Reward details (Coins, badge title, card gift) in JSON
    reward_granted_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:
        return f"<SeasonLeaderboardSnapshot season={self.season_number} rank=#{self.final_rank} user={self.telegram_id} coins={self.coins_collected} prize={self.prize_won}>"
