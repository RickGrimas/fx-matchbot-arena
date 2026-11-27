from datetime import datetime
from sqlalchemy import String, Integer, DateTime, ForeignKey, UniqueConstraint, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base


class UserTask(Base):
    __tablename__ = "user_tasks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    task_id: Mapped[int] = mapped_column(Integer, ForeignKey("tasks.id", ondelete="CASCADE"), index=True, nullable=False)
    
    # Status: "pending", "in_progress", "pending_review", "completed", "failed"
    status: Mapped[str] = mapped_column(String(32), default="pending", index=True, nullable=False)
    
    started_at: Mapped[datetime | None] = mapped_column(DateTime, default=None, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, default=None, nullable=True)
    
    # Audit sequence number for client proof (1 to N)
    order_index: Mapped[int | None] = mapped_column(Integer, default=None, nullable=True, index=True)
    
    screenshot_url: Mapped[str | None] = mapped_column(String, default=None, nullable=True)
    local_screenshot_path: Mapped[str | None] = mapped_column(String(500), default=None, nullable=True)
    screenshot_hash: Mapped[str | None] = mapped_column(String(64), index=True, default=None, nullable=True)
    ai_response_log: Mapped[str | None] = mapped_column(Text, default=None, nullable=True)
    
    attempts_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow
    )

    task = relationship("Task", back_populates="user_tasks")
    user = relationship("User", backref="user_tasks")

    __table_args__ = (
        UniqueConstraint("user_id", "task_id", name="uq_user_task_pair"),
    )

    def __repr__(self) -> str:
        return f"<UserTask id={self.id} user_id={self.user_id} task_id={self.task_id} status={self.status}>"
