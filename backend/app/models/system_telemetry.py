from datetime import datetime
from typing import Optional
from sqlalchemy import String, Integer, BigInteger, Float, DateTime, Boolean
from sqlalchemy.orm import Mapped, mapped_column
from app.models.base import Base


class SystemTelemetryConfig(Base):
    """
    Server & Database Telemetry configuration.
    Tracks monthly billing cycles, host capacity limits, and alert thresholds for Super Admin (843508714).
    """
    __tablename__ = "system_telemetry_configs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    key: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)  # e.g., 'primary_host'
    service_name: Mapped[str] = mapped_column(String(64), default="Render & Supabase", nullable=False)
    
    monthly_cost_usd: Mapped[float] = mapped_column(Float, default=7.0, nullable=False)
    billing_cycle_day: Mapped[int] = mapped_column(Integer, default=1, nullable=False)  # 1-31 of each month
    last_billing_alert_sent_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    
    max_disk_mb: Mapped[float] = mapped_column(Float, default=500.0, nullable=False)  # Supabase free limit is 500MB
    max_ram_mb: Mapped[float] = mapped_column(Float, default=512.0, nullable=False)   # Render web service limit
    
    notify_admin_telegram_id: Mapped[int] = mapped_column(BigInteger, default=843508714, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def __repr__(self) -> str:
        return f"<SystemTelemetryConfig key={self.key} cycle_day={self.billing_cycle_day} admin={self.notify_admin_telegram_id}>"
