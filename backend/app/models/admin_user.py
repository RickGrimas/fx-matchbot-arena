from datetime import datetime
from typing import List, Optional
from sqlalchemy import BigInteger, String, Integer, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base


class AdminUser(Base):
    __tablename__ = "admin_users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    telegram_id: Mapped[int] = mapped_column(BigInteger, unique=True, index=True, nullable=False)
    username: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    full_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    role: Mapped[str] = mapped_column(String(32), default="sub_admin", nullable=False)  # "super_admin", "sub_admin"
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    
    # 2FA OTP for desktop login
    otp_code: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    otp_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    last_login_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    permissions: Mapped[List["AdminPermission"]] = relationship(
        "AdminPermission",
        back_populates="admin",
        cascade="all, delete-orphan",
        lazy="selectin"
    )

    def has_permission(self, perm_key: str) -> bool:
        if self.role == "super_admin":
            return True
        for p in self.permissions:
            if not p.is_enabled:
                continue
            if p.permission_key in ("*", perm_key):
                return True
            # Compatibility between can_manage_cards and can_manage_spin_decoy
            if perm_key == "can_manage_cards" and p.permission_key in ("can_manage_spin_decoy", "can_manage_cards"):
                return True
            if perm_key == "can_manage_spin_decoy" and p.permission_key in ("can_manage_cards", "can_manage_spin_decoy"):
                return True
            # Compatibility for tournaments and seasons management
            if perm_key in ("can_manage_seasons", "can_manage_tournaments") and p.permission_key in ("can_manage_seasons", "can_manage_tournaments"):
                return True
            # Compatibility for match management and dispute resolution
            if perm_key in ("can_manage_matches", "can_view_matches", "can_resolve_disputes") and p.permission_key in ("can_manage_matches", "can_view_matches", "can_resolve_disputes"):
                return True
            # Compatibility for onboarding management
            if perm_key == "can_manage_onboarding" and p.permission_key in ("can_manage_onboarding", "can_manage_rules", "*"):
                return True
        return False

    def __repr__(self) -> str:
        return f"<AdminUser id={self.id} telegram_id={self.telegram_id} role={self.role}>"


class AdminPermission(Base):
    __tablename__ = "admin_permissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    admin_id: Mapped[int] = mapped_column(Integer, ForeignKey("admin_users.id", ondelete="CASCADE"), nullable=False, index=True)
    permission_key: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    admin: Mapped["AdminUser"] = relationship("AdminUser", back_populates="permissions")

    def __repr__(self) -> str:
        return f"<AdminPermission admin_id={self.admin_id} key={self.permission_key} enabled={self.is_enabled}>"


class AdminAuditLog(Base):
    __tablename__ = "admin_audit_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    admin_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("admin_users.id", ondelete="SET NULL"), nullable=True)
    admin_name: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    target: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    def __repr__(self) -> str:
        return f"<AdminAuditLog id={self.id} action={self.action} admin_id={self.admin_id}>"
