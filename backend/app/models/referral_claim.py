from datetime import datetime
from sqlalchemy import BigInteger, String, Integer, DateTime, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class ReferralMilestoneClaim(Base):
    __tablename__ = "referral_milestone_claims"
    __table_args__ = (
        UniqueConstraint("user_id", "milestone_target", name="uq_user_referral_milestone"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    telegram_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    milestone_target: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    reward_coins: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    reward_spins: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    math_mode: Mapped[str] = mapped_column(String(32), default="linear", nullable=False)
    claimed_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:
        return (
            f"<ReferralMilestoneClaim id={self.id} user_id={self.user_id} "
            f"milestone={self.milestone_target} coins={self.reward_coins} spins={self.reward_spins}>"
        )
