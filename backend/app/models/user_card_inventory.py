from datetime import datetime
from typing import Optional
from sqlalchemy import BigInteger, String, Integer, Boolean, DateTime, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class UserCardInventory(Base):
    """
    User Card Inventory Model:
    Tracks cards unlocked by players, ensuring past season cards
    remain in their permanent collection forever.
    """
    __tablename__ = "user_card_inventories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(Integer, ForeignKey("users.id", ondelete="CASCADE"), index=True, nullable=False)
    telegram_id: Mapped[int] = mapped_column(BigInteger, index=True, nullable=False)

    card_id: Mapped[int] = mapped_column(Integer, ForeignKey("season_cards.id", ondelete="CASCADE"), index=True, nullable=False)
    card_code: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    season_number: Mapped[int] = mapped_column(Integer, index=True, nullable=False)

    unlocked_level: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_favorite: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    unlocked_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:
        return f"<UserCardInventory user={self.telegram_id} card='{self.card_code}' s={self.season_number} lvl={self.unlocked_level}>"
