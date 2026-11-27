from datetime import datetime
from sqlalchemy import String, Integer, Boolean, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base


class Task(Base):
    __tablename__ = "tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(150), nullable=False)
    description: Mapped[str | None] = mapped_column(String(500), nullable=True)
    
    # Platform / Category: "telegram", "youtube", "instagram", "tiktok", "partner"
    task_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    
    # Verification method: "telegram_bot", "youtube_inapp", "ai_screenshot", "timer"
    verification_method: Mapped[str] = mapped_column(String(32), nullable=False)
    
    # Specific action type: "account_follow", "post_like", "video_watch", "channel_join"
    action_type: Mapped[str] = mapped_column(String(32), default="account_follow", nullable=False)
    
    # Sponsor / Client information
    sponsor_name: Mapped[str | None] = mapped_column(String(128), default=None, nullable=True)
    
    # Target URL (e.g. https://t.me/apex_vanguard, https://youtube.com/watch?v=...)
    target_url: Mapped[str] = mapped_column(String(500), nullable=False)
    
    # Target Identifier (e.g. Telegram chat_id/channel "@apex_channel", YouTube Video ID "abc123xyz", IG "@apex_pubg")
    target_identifier: Mapped[str | None] = mapped_column(String(150), nullable=True)
    
    # Limits & Completion tracking
    target_limit: Mapped[int] = mapped_column(Integer, default=0, nullable=False) # 0 = unlimited
    current_completions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    
    # Lifecycle & Queue rotation: "active", "queued", "paused", "completed_limit"
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False, index=True)
    is_auto_switch: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    queue_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False, index=True)
    
    # Rewards
    reward_coins: Mapped[int] = mapped_column(Integer, default=500, nullable=False)
    reward_spin_tickets: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    
    # Timers and thresholds
    required_watch_seconds: Mapped[int] = mapped_column(Integer, default=30, nullable=False)
    timer_seconds: Mapped[int] = mapped_column(Integer, default=25, nullable=False)
    
    # Visual cues
    icon: Mapped[str] = mapped_column(String(64), default="task_alt", nullable=False)
    badge_text: Mapped[str | None] = mapped_column(String(64), nullable=True)
    
    # Ordering & status
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, index=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    user_tasks = relationship("UserTask", back_populates="task", cascade="all, delete-orphan")

    def __repr__(self) -> str:
        return f"<Task id={self.id} title={self.title} type={self.task_type} active={self.is_active}>"
