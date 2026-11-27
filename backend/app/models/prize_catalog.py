from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, Float, Boolean, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class PrizeCatalogItem(Base):
    """
    Master pool/catalog of prizes managed by admins in standard admin panel.
    Prizes from this pool are auto-rotated/populated into the 15 active daily wheel sectors.
    """
    __tablename__ = "prize_catalog"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    reward_type: Mapped[str] = mapped_column(String(32), default="ball", nullable=False)  # "uc", "ball", "shield", "ticket", "item", "coins", "booster", "vip", "spin"
    amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    tier: Mapped[str] = mapped_column(String(16), default="normal", nullable=False)  # "normal" or "high"
    default_weight: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    daily_max_drop: Mapped[int] = mapped_column(Integer, default=-1, nullable=False)
    weekly_max_drop: Mapped[int] = mapped_column(Integer, default=-1, nullable=False)
    monthly_max_drop: Mapped[int] = mapped_column(Integer, default=-1, nullable=False)
    icon_name: Mapped[Optional[str]] = mapped_column(String(64), default="gift", nullable=True)
    color_hex: Mapped[Optional[str]] = mapped_column(String(32), default="#00f0ff", nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:
        return f"<PrizeCatalogItem id={self.id} title={self.title} tier={self.tier} type={self.reward_type} amount={self.amount}>"
