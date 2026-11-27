from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, Boolean, Text, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class SeasonCard(Base):
    """
    Season Card Master Model:
    Supports multi-season card staging, draft preparation,
    authoritative live Gacha pools, and card re-usability / cloning.
    """
    __tablename__ = "season_cards"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    season_id: Mapped[Optional[int]] = mapped_column(Integer, index=True, nullable=True)
    season_number: Mapped[int] = mapped_column(Integer, default=1, index=True, nullable=False)

    code: Mapped[str] = mapped_column(String(32), index=True, nullable=False)  # "FX-01", "FX-S2-01"
    name_uz: Mapped[str] = mapped_column(String(128), nullable=False)
    name_ru: Mapped[str] = mapped_column(String(128), nullable=False)
    name_en: Mapped[str] = mapped_column(String(128), nullable=False)

    subtitle_uz: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    subtitle_ru: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    subtitle_en: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)

    rarity: Mapped[str] = mapped_column(String(24), index=True, nullable=False)  # "standard", "mythic", "gold", "epic"
    rating: Mapped[int] = mapped_column(Integer, default=95, nullable=False)
    stage: Mapped[str] = mapped_column(String(16), default="I", nullable=False)  # "I", "II", "III"

    # 3D Visuals & Assets
    image_url: Mapped[str] = mapped_column(String(512), nullable=False)
    accent_hex: Mapped[str] = mapped_column(String(16), default="#4ADE80", nullable=False)
    secondary_hex: Mapped[str] = mapped_column(String(16), default="#22C55E", nullable=False)
    secondary_accent_hex: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    emblem_icon: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    weapon_tag: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)

    # Serialized Stats: e.g. {"atk": 95, "def": 88, "spd": 94}
    stats_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # Gacha Drop & Odds
    drop_tier: Mapped[str] = mapped_column(String(16), default="medium", nullable=False)  # "high", "medium", "low", "zero"
    coin_level_cost: Mapped[int] = mapped_column(Integer, default=2000, nullable=False)
    grid_position: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)  # 1..25 slot

    # Lifecycle: "draft" (in prep for next season), "active" (live in current season), "archived" (past seasons)
    status: Mapped[str] = mapped_column(String(24), default="draft", index=True, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True, nullable=False)

    # Reusability & Cloning linkage
    original_card_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    times_reused: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )

    def __repr__(self) -> str:
        return f"<SeasonCard id={self.id} code='{self.code}' season={self.season_number} status='{self.status}'>"
