from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, BigInteger, Text, DateTime, Boolean, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class UserBugReport(Base):
    """
    User submitted bug report, suggestion, or complaint registry (via Telegram Bot or Mini App).
    Enriched with category, client breadcrumbs, AI triage analysis, and two-way admin response.
    """
    __tablename__ = "user_bug_reports"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    telegram_id: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True, index=True)
    
    # Report Classification: 'bug', 'suggestion', 'complaint', 'feedback'
    report_type: Mapped[str] = mapped_column(String(32), default="bug", nullable=False, index=True)
    category: Mapped[str] = mapped_column(String(64), default="general", nullable=False)  # wheel, tap_coin, cards, tasks, profile, other
    description: Mapped[str] = mapped_column(Text, nullable=False)
    screenshot_file_id: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    screenshot_url: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    voice_file_id: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    
    device_info: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # Client OS, browser, app version
    breadcrumbs_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # Last 15 actions
    
    status: Mapped[str] = mapped_column(String(32), default="pending", nullable=False, index=True)  # pending, in_review, resolved, rejected, plan_approved
    ai_triage_category: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)  # A_confusion, B_spam, C_real_bug
    ai_analysis: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ai_response_to_user: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    
    linked_issue_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("system_issues.id", ondelete="SET NULL"), nullable=True)
    
    # Bounty & Rewards
    reward_granted: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    reward_type: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)  # 'bug_bounty', 'idea_bounty', 'manual'
    reward_coins: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reward_spins: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    
    # Two-Way Admin Reply & Review Notes
    admin_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    admin_reply_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    admin_replied_by: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)  # Admin Telegram ID
    replied_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)

    def __repr__(self) -> str:
        return f"<UserBugReport id={self.id} type={self.report_type} user={self.user_id} status={self.status}>"


# Semantic alias for broader feedback, suggestions, and complaints
UserFeedback = UserBugReport
