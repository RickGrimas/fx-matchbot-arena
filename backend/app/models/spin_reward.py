from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, Float, Boolean, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class SpinRewardSecret(Base):
    """
    True RNG probability matrix and constraints.
    Only accessible and editable via the Secret Room!
    """
    __tablename__ = "spin_rewards_secret"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    slot_index: Mapped[int] = mapped_column(Integer, unique=True, index=True)  # 1 to 15
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    reward_type: Mapped[str] = mapped_column(String(32), default="ball", nullable=False)  # "uc", "ball", "shield", "ticket", "item", "coins", "booster", "vip", "spin"
    amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    tier: Mapped[str] = mapped_column(String(16), default="normal", nullable=False)  # "normal" or "high"
    
    # Real RNG probability weight (higher = more likely)
    probability_weight: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    
    # Multi-tier drop caps (-1 = unlimited, 0 = 0 drops allowed / blocked, >0 = strict cap)
    daily_max_drop: Mapped[int] = mapped_column(Integer, default=-1, nullable=False)
    current_day_drops: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_drop_reset_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    weekly_max_drop: Mapped[int] = mapped_column(Integer, default=-1, nullable=False)
    current_week_drops: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_week_reset_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    monthly_max_drop: Mapped[int] = mapped_column(Integer, default=-1, nullable=False)
    current_month_drops: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_month_reset_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    icon_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    color_hex: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:
        return f"<SpinRewardSecret slot={self.slot_index} title={self.title} weight={self.probability_weight}>"


class SpinRewardDecoy(Base):
    """
    Decoy (fake) configuration displayed to sub-admins in the standard admin panel.
    Read-only for sub-admins so they see a convincing, fair display without knowing the true RNG weights.
    """
    __tablename__ = "spin_rewards_decoy"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    slot_index: Mapped[int] = mapped_column(Integer, unique=True, index=True)  # 1 to 15
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    reward_type: Mapped[str] = mapped_column(String(32), default="ball", nullable=False)
    amount: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    tier: Mapped[str] = mapped_column(String(16), default="normal", nullable=False)  # "normal" or "high"
    
    # Displayed fake percentage (e.g., 6.66% or fair distribution)
    fake_percentage: Mapped[float] = mapped_column(Float, default=6.66, nullable=False)
    icon_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    color_hex: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:
        return f"<SpinRewardDecoy slot={self.slot_index} title={self.title} fake_pct={self.fake_percentage}>"
