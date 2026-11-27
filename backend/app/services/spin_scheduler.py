import asyncio
import logging
from datetime import datetime, timezone, timedelta
from typing import Optional

logger = logging.getLogger("fxtdm.spin_scheduler")


class DailySpinScheduler:
    """
    Automated background scheduler for Omad Barabani daily 00:00 midnight rotation.
    - Monitors calendar date rollover in Tashkent timezone (UTC+5).
    - At 00:00 Tashkent time, automatically repopulates the 15 active wheel sectors
      from the Master Prize Catalog configured by admins.
    - Resets all daily drop counters.
    """

    def __init__(self):
        self._running: bool = False
        self._task: Optional[asyncio.Task] = None
        self._last_rotation_date: Optional[str] = None
        self._last_rotation_time: Optional[datetime] = None

    def start(self):
        """Start the background 00:00 scheduler task."""
        if not self._running:
            self._running = True
            self._task = asyncio.create_task(self._scheduler_loop())
            logger.info("DailySpinScheduler background task started (Tashkent 00:00 timezone monitor).")

    def stop(self):
        """Stop the background scheduler."""
        self._running = False
        if self._task:
            self._task.cancel()
            logger.info("DailySpinScheduler background task stopped.")

    @property
    def last_rotation_date(self) -> Optional[str]:
        return self._last_rotation_date

    @property
    def last_rotation_time(self) -> Optional[datetime]:
        return self._last_rotation_time

    async def _scheduler_loop(self):
        """Periodic loop checking for Tashkent midnight rollover."""
        from app.db.session import AsyncSessionLocal
        from app.services.spin_service import (
            seed_spin_system,
            rotate_wheel_from_catalog,
            get_tashkent_now
        )

        # On initial startup: ensure spin tables are seeded
        try:
            async with AsyncSessionLocal() as session:
                await seed_spin_system(session)
                now_tashkent = get_tashkent_now()
                self._last_rotation_date = now_tashkent.strftime("%Y-%m-%d")
                self._last_rotation_time = now_tashkent
                logger.info(f"DailySpinScheduler initialized. Current Tashkent date: {self._last_rotation_date}")
        except Exception as e:
            logger.error(f"Error during initial spin system check: {e}")

        while self._running:
            try:
                # Check every 20 seconds
                await asyncio.sleep(20)

                now_tashkent = get_tashkent_now()
                today_str = now_tashkent.strftime("%Y-%m-%d")

                # If date changed in Tashkent timezone, it has crossed 00:00:00 midnight!
                if self._last_rotation_date and today_str != self._last_rotation_date:
                    logger.info(f"00:00 Midnight detected in Tashkent! Triggering automatic wheel rotation for date: {today_str}...")
                    
                    async with AsyncSessionLocal() as session:
                        result = await rotate_wheel_from_catalog(
                            session,
                            triggered_by=f"AUTO_00_00_MIDNIGHT_{today_str}"
                        )
                        self._last_rotation_date = today_str
                        self._last_rotation_time = now_tashkent
                        logger.info(f"Automatic 00:00 wheel rotation completed: {result.get('message')}")

            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Unexpected error in DailySpinScheduler loop: {e}", exc_info=True)
                await asyncio.sleep(10)


# Global singleton instance
spin_scheduler = DailySpinScheduler()
