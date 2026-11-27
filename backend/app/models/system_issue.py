from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, Text, DateTime
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class SystemIssue(Base):
    """
    Automated System Issue & Self-Healing Registry.
    Stores unhandled exceptions, runtime crashes, and AI agent auto-fix logs.
    """
    __tablename__ = "system_issues"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    issue_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    error_type: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    error_message: Mapped[str] = mapped_column(Text, nullable=False)
    stack_trace: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    endpoint: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    http_method: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    severity: Mapped[str] = mapped_column(String(16), default="P1", nullable=False, index=True)  # P0, P1, P2, P3
    status: Mapped[str] = mapped_column(String(32), default="open", nullable=False, index=True)  # open, triaged, fixing, fixed, ignored
    occurrences_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    resolved_by: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)  # e.g., 'ai_agent', 'admin:843508714'
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    git_branch: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    git_commit: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    def __repr__(self) -> str:
        return f"<SystemIssue id={self.id} hash={self.issue_hash} severity={self.severity} status={self.status}>"
