from datetime import datetime
from typing import Optional
from sqlalchemy import BigInteger, String, Integer, Float, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.models.base import Base


class UserSpinInventory(Base):
    """
    User Spin Inventory Model:
    Tracks persistent items won from Omad Barabani (Lucky Wheel):
    - UC vouchers (pending manual delivery by admin via Midasbuy or automated)
    - VIP match tickets & tournament passes
    - ELO rating boosters (X2, X3)
    - Crate coupons & special airdrops / skins
    """
    __tablename__ = "user_spin_inventories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    telegram_id: Mapped[int] = mapped_column(BigInteger, index=True, nullable=False)

    reward_type: Mapped[str] = mapped_column(String(32), index=True, nullable=False)  # "uc", "ticket", "vip", "booster", "item", "crate"
    title: Mapped[str] = mapped_column(String(128), nullable=False)
    amount: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    
    # Status lifecycle:
    # - "pending": Awaiting admin verification/delivery (e.g., UC payouts, physical skins)
    # - "delivered": UC sent to player via Midasbuy / PUBG ID
    # - "available": Stored in player reserve/inventory, ready to be activated or consumed
    # - "used": Consumed (e.g., booster used in a duel, ticket admitted to tournament)
    # - "rejected": Cancelled or refunded by admin
    status: Mapped[str] = mapped_column(String(24), default="pending", index=True, nullable=False)

    voucher_code: Mapped[Optional[str]] = mapped_column(String(64), unique=True, index=True, nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)  # e.g., "PUBG ID: 512345678"
    admin_notes: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)  # Admin transaction / Midasbuy receipt ID

    icon_name: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    color_hex: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    delivered_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    user = relationship("User", backref="spin_inventory_items")

    def __repr__(self) -> str:
        return f"<UserSpinInventory id={self.id} user_id={self.user_id} title='{self.title}' type='{self.reward_type}' status='{self.status}'>"
