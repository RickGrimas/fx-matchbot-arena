import asyncio
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Any

from sqlalchemy import select
from app.db.session import AsyncSessionLocal
from app.models.system_telemetry import SystemTelemetryConfig
from app.services.telemetry_service import telemetry_service
from app.core.config import settings

logger = logging.getLogger("fxtdm.billing_alert")

DEFAULT_HEAD_ADMIN_ID = 843508714


class BillingAlertService:
    """
    Automated Billing Monitor & Telegram Alert Dispatcher for Super Admin (843508714).
    Notifies head admin 3 days, 2 days and 1 day prior to server hosting renewal dates.
    """

    @staticmethod
    async def check_and_send_alert(bot=None, force: bool = False) -> Dict[str, Any]:
        """
        Check days remaining until server renewal and dispatch Telegram alert if <= 3 days.
        Guarantees only 1 alert is sent per 24 hours unless `force=True`.
        """
        try:
            async with AsyncSessionLocal() as session:
                config = await telemetry_service.get_or_create_config(session)
                countdown = telemetry_service.calculate_billing_countdown(config.billing_cycle_day)
                days_left = countdown["days_remaining"]
                target_date = countdown["target_date"]
                admin_id = config.notify_admin_telegram_id or DEFAULT_HEAD_ADMIN_ID

                # Measure current DB size and active connections
                health = await telemetry_service.get_system_health_report(session)
                db_info = health.get("database", {})
                db_size = db_info.get("size_mb", 0.0)
                max_disk = db_info.get("max_disk_mb", 500.0)
                disk_pct = db_info.get("disk_usage_percent", 0.0)
                active_conns = db_info.get("active_connections", 1)

                now = datetime.utcnow()
                already_alerted_today = False
                if config.last_billing_alert_sent_at:
                    delta = now - config.last_billing_alert_sent_at
                    if delta.total_seconds() < 82800:  # 23 hours
                        already_alerted_today = True

                # Alert trigger conditions: days_left <= 3 and not alerted today (or forced)
                should_alert = force or (days_left <= 3 and not already_alerted_today)

                if not should_alert:
                    return {
                        "alert_sent": False,
                        "reason": "Not within warning threshold or already alerted today",
                        "days_remaining": days_left,
                        "target_date": target_date,
                    }

                # Construct Telegram Alert Message
                urgency_icon = "🚨" if days_left <= 1 else "💳"
                msg_text = (
                    f"{urgency_icon} <b>DIQQAT: SERVER TO'LOVI MUDDATI YAQINLASHMOQDA!</b>\n\n"
                    f"🏢 <b>Xizmat:</b> {config.service_name}\n"
                    f"📅 <b>To'lov sanasi:</b> <code>{target_date}</code>\n"
                    f"⏳ <b>Qolgan vaqt:</b> <b>{days_left} kun qoldi</b>\n"
                    f"💰 <b>Oylik reja:</b> <b>${config.monthly_cost_usd:.2f} USD</b>\n\n"
                    f"📊 <b>Tizim Resurslari:</b>\n"
                    f"• Ma'lumotlar bazasi: <b>{db_size} MB / {max_disk} MB ({disk_pct}%)</b>\n"
                    f"• Jonli ulanishlar: <b>{active_conns} ta faol pool</b>\n\n"
                    f"⚠️ <i>Server to'xtab qolmasligi va o'yinchilarda uzilish bo'lmasligi uchun "
                    f"bank kartangizda yetarli mablag' borligini tekshirib qo'ying.</i>"
                )

                if bot:
                    try:
                        await bot.send_message(
                            chat_id=admin_id,
                            text=msg_text,
                            parse_mode="HTML"
                        )
                        logger.info(f"Billing alert successfully dispatched to Head Admin ({admin_id}). Days left: {days_left}")
                    except Exception as send_err:
                        logger.error(f"Failed to send billing alert Telegram message: {send_err}")
                        return {"alert_sent": False, "error": str(send_err), "days_remaining": days_left}

                # Record alert dispatch timestamp
                config.last_billing_alert_sent_at = now
                await session.commit()

                return {
                    "alert_sent": True,
                    "admin_id": admin_id,
                    "days_remaining": days_left,
                    "target_date": target_date,
                }
        except Exception as e:
            logger.error(f"Billing alert check exception: {e}")
            return {"alert_sent": False, "error": str(e)}


class BillingAlertScheduler:
    """
    Background worker that runs every 6 hours to verify hosting billing dates
    and notify Head Admin (843508714).
    """

    def __init__(self):
        self._running: bool = False
        self._task: Optional[asyncio.Task] = None

    def start(self, bot=None):
        if not self._running:
            self._running = True
            self._task = asyncio.create_task(self._loop(bot))
            logger.info("BillingAlertScheduler started (checks hosting renewal schedule every 6 hours).")

    def stop(self):
        self._running = False
        if self._task:
            self._task.cancel()
            logger.info("BillingAlertScheduler stopped.")

    async def _loop(self, bot):
        # Initial delay of 60 seconds after server startup
        await asyncio.sleep(60)
        while self._running:
            try:
                await BillingAlertService.check_and_send_alert(bot=bot, force=False)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in BillingAlertScheduler loop: {e}")

            # Sleep 6 hours (21600 seconds) between checks
            await asyncio.sleep(21600)


billing_alert_service = BillingAlertService()
billing_alert_scheduler = BillingAlertScheduler()
