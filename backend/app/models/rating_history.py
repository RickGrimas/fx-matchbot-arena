from datetime import datetime
from typing import Optional
from sqlalchemy import Integer, Float, String, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base


class RatingHistory(Base):
    """
    Historical ELO snapshots to track:
    - Top gainers (eng ko'p ko'tarilganlar)
    - Top fallers (eng ko'p tushganlar)
    - Stable players
    - Inactive / stagnant (muallaq) players
    across selectable timeframes (24 hours, 7 days, 30 days, all season).
    """
    __tablename__ = "rating_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    elo_before: Mapped[float] = mapped_column(Float, nullable=False)
    elo_after: Mapped[float] = mapped_column(Float, nullable=False)
    elo_change: Mapped[float] = mapped_column(Float, nullable=False)
    match_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("matches.id", ondelete="SET NULL"), nullable=True, index=True)
    reason: Mapped[str] = mapped_column(String(64), default="match_result", nullable=False)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, index=True, nullable=False)

    # Relationships
    user: Mapped["User"] = relationship("User", foreign_keys=[user_id])

    def __repr__(self) -> str:
        return f"<RatingHistory user_id={self.user_id} delta={self.elo_change} at={self.created_at}>"
