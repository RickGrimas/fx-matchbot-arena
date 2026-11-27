from datetime import datetime, timezone
from sqlalchemy import String, Integer, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base


class Match(Base):
    __tablename__ = "matches"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    
    host_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id"), nullable=False)
    guest_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    
    # Status: "queued", "lobby", "in_progress", "verifying", "completed", "disputed", "cancelled"
    status: Mapped[str] = mapped_column(String(32), default="queued", index=True)
    
    # Weapon: "M416" or "M24"
    weapon: Mapped[str] = mapped_column(String(16), default="M416", nullable=False)
    
    # Results
    host_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    guest_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    winner_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    
    # Anti-Cheat & Room Info
    room_code: Mapped[str | None] = mapped_column(String(32), nullable=True)
    verifier_code: Mapped[str | None] = mapped_column(String(8), nullable=True) # 4-digit code for screenshot OCR
    screenshot_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    host_screenshot_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    guest_screenshot_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    screenshot_hash: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    ai_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    ai_confidence: Mapped[str | None] = mapped_column(String(32), nullable=True)
    dispute_reason: Mapped[str | None] = mapped_column(String(512), nullable=True)
    is_afk_reported: Mapped[bool] = mapped_column(Boolean, default=False)
    afk_reported_by_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
    
    # 15-minute Timer
    expires_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True, index=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    # Relationships
    host: Mapped["User"] = relationship("User", foreign_keys=[host_id])
    guest: Mapped["User | None"] = relationship("User", foreign_keys=[guest_id])
    winner: Mapped["User | None"] = relationship("User", foreign_keys=[winner_id])

    def __repr__(self) -> str:
        return f"<Match id={self.id} status={self.status} host_id={self.host_id} guest_id={self.guest_id}>"
