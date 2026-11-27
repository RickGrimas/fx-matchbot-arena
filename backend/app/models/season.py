from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, Boolean, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class Season(Base):
    """
    Season Catalog Model:
    Tracks 2-month competitive seasons, active status, start/end dates,
    and cumulative season statistics.
    """
    __tablename__ = "seasons"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    number: Mapped[int] = mapped_column(Integer, unique=True, index=True, nullable=False)  # 1, 2, 3...
    name: Mapped[str] = mapped_column(String(128), nullable=False)  # e.g. "Season 1: Genesis"
    theme_code: Mapped[Optional[str]] = mapped_column(String(64), default="genesis", nullable=True)

    # Lifecycle: "draft" (in prep), "active" (live), "archived" (completed)
    status: Mapped[str] = mapped_column(String(24), default="draft", index=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)

    # Tournament timeline window
    start_date: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    end_date: Mapped[datetime] = mapped_column(DateTime, nullable=False)

    # Prize pool configuration
    prize_1st: Mapped[Optional[str]] = mapped_column(String(128), default="1800 UC", nullable=True)
    prize_2nd: Mapped[Optional[str]] = mapped_column(String(128), default="660 UC", nullable=True)
    prize_3rd: Mapped[Optional[str]] = mapped_column(String(128), default="325 UC", nullable=True)

    # Telemetry snapshots
    total_participants: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_coins_collected: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_coins_rewarded: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_matches: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )

    def __repr__(self) -> str:
        return f"<Season id={self.id} number={self.number} name='{self.name}' status='{self.status}' is_active={self.is_active}>"
