import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
from sqlalchemy import select, func, or_, and_, update

from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.models.spin_reward import SpinRewardSecret
from app.models.user_card_inventory import UserCardInventory
from app.models.system_issue import SystemIssue
from app.services.telemetry_service import telemetry_service

logger = logging.getLogger("fxtdm.business_logic_auditor")


class BusinessLogicAuditorService:
    """
    FX ARENA - Autonomous Business Logic & Economy Integrity Auditor.
    Monitors, detects, and repairs data anomalies, exploit residues,
    and rule violations across Coins, Energy, Spins, and Cards.
    """

    async def run_audit(self, auto_fix: bool = False) -> Dict[str, Any]:
        """
        Execute comprehensive sanity checks across all primary business rules.
        If auto_fix is True, safely corrects trivial anomalies (e.g. clamp energy).
        """
        anomalies: List[Dict[str, Any]] = []
        fixed_count = 0

        async with AsyncSessionLocal() as session:
            # ---------------------------------------------------------
            # Rule 1: Negative Coins & Lifetime Coins Inconsistency
            # ---------------------------------------------------------
            negative_coins_stmt = select(User).where(User.coins < 0)
            res = await session.execute(negative_coins_stmt)
            neg_users = res.scalars().all()
            for u in neg_users:
                anomaly = {
                    "rule": "CURRENCY_NEGATIVE_COINS",
                    "severity": "P0",
                    "user_id": u.id,
                    "telegram_id": u.telegram_id,
                    "field": "coins",
                    "current_value": u.coins,
                    "expected": ">= 0",
                    "fixed": False,
                }
                if auto_fix:
                    u.coins = 0
                    anomaly["fixed"] = True
                    fixed_count += 1
                anomalies.append(anomaly)

            # Inconsistent lifetime coins (lifetime_coins < coins)
            lifetime_stmt = select(User).where(User.lifetime_coins < User.coins)
            res = await session.execute(lifetime_stmt)
            inconsistent_users = res.scalars().all()
            for u in inconsistent_users:
                anomaly = {
                    "rule": "CURRENCY_LIFETIME_DESYNC",
                    "severity": "P2",
                    "user_id": u.id,
                    "telegram_id": u.telegram_id,
                    "field": "lifetime_coins",
                    "current_value": u.lifetime_coins,
                    "expected": f">= {u.coins}",
                    "fixed": False,
                }
                if auto_fix:
                    u.lifetime_coins = u.coins
                    anomaly["fixed"] = True
                    fixed_count += 1
                anomalies.append(anomaly)

            # ---------------------------------------------------------
            # Rule 2: Energy Bounds (0 <= energy <= 3000)
            # ---------------------------------------------------------
            overflow_energy_stmt = select(User).where(User.energy > 3000)
            res = await session.execute(overflow_energy_stmt)
            overflow_users = res.scalars().all()
            for u in overflow_users:
                anomaly = {
                    "rule": "ENERGY_OVERFLOW",
                    "severity": "P2",
                    "user_id": u.id,
                    "telegram_id": u.telegram_id,
                    "field": "energy",
                    "current_value": u.energy,
                    "expected": "<= 3000",
                    "fixed": False,
                }
                if auto_fix:
                    u.energy = 3000
                    anomaly["fixed"] = True
                    fixed_count += 1
                anomalies.append(anomaly)

            negative_energy_stmt = select(User).where(User.energy < 0)
            res = await session.execute(negative_energy_stmt)
            neg_energy_users = res.scalars().all()
            for u in neg_energy_users:
                anomaly = {
                    "rule": "ENERGY_NEGATIVE",
                    "severity": "P1",
                    "user_id": u.id,
                    "telegram_id": u.telegram_id,
                    "field": "energy",
                    "current_value": u.energy,
                    "expected": ">= 0",
                    "fixed": False,
                }
                if auto_fix:
                    u.energy = 0
                    anomaly["fixed"] = True
                    fixed_count += 1
                anomalies.append(anomaly)

            # ---------------------------------------------------------
            # Rule 3: Negative Spin & Tap Counters
            # ---------------------------------------------------------
            neg_spins_stmt = select(User).where(or_(User.bonus_spins < 0, User.daily_spins_count < 0))
            res = await session.execute(neg_spins_stmt)
            neg_spin_users = res.scalars().all()
            for u in neg_spin_users:
                anomaly = {
                    "rule": "SPIN_NEGATIVE_COUNTER",
                    "severity": "P1",
                    "user_id": u.id,
                    "telegram_id": u.telegram_id,
                    "field": "bonus_spins / daily_spins_count",
                    "current_value": f"bonus={u.bonus_spins}, daily={u.daily_spins_count}",
                    "expected": ">= 0",
                    "fixed": False,
                }
                if auto_fix:
                    u.bonus_spins = max(0, u.bonus_spins)
                    u.daily_spins_count = max(0, u.daily_spins_count)
                    anomaly["fixed"] = True
                    fixed_count += 1
                anomalies.append(anomaly)

            # ---------------------------------------------------------
            # Rule 4: Spin Wheel 15-Sectors Completeness
            # ---------------------------------------------------------
            slot_count_stmt = select(func.count(SpinRewardSecret.id)).where(SpinRewardSecret.is_active == True)
            res = await session.execute(slot_count_stmt)
            active_slots = res.scalar() or 0
            if active_slots != 15:
                anomalies.append({
                    "rule": "SPIN_SECTOR_COUNT_MISMATCH",
                    "severity": "P0",
                    "field": "spin_rewards_secret.is_active",
                    "current_value": active_slots,
                    "expected": 15,
                    "fixed": False,
                })

            # Commit any auto-fixed entities
            if auto_fix and fixed_count > 0:
                await session.commit()
                logger.info(f"Business logic auditor auto-fixed {fixed_count} entities.")

        # Log critical anomalies into SystemIssue telemetry
        if anomalies:
            for an in anomalies:
                if not an["fixed"] or an["severity"] in ("P0", "P1"):
                    try:
                        err_type = "BUSINESS_LOGIC_ANOMALY"
                        title = f"Anomaly: [{an['rule']}] User #{an.get('user_id', 'N/A')} {an['field']}={an['current_value']}"
                        err_msg = f"Business Rule Violated: {an['rule']}. Field '{an['field']}' has value {an['current_value']}, expected {an['expected']}."
                        await telemetry_service.log_unhandled_exception(
                            error=Exception(err_msg),
                            endpoint=f"audit://{an['rule'].lower()}",
                            http_method="INTERNAL_AUDIT",
                            severity=an["severity"],
                            custom_notes=f"Auto-fixed: {an['fixed']}. Target ID: {an.get('user_id', 'Global')}"
                        )
                    except Exception as te:
                        logger.debug(f"Failed to record audit anomaly into telemetry: {te}")

        return {
            "success": True,
            "scanned_at": datetime.utcnow().isoformat(),
            "anomalies_count": len(anomalies),
            "auto_fixed_count": fixed_count,
            "anomalies": anomalies,
            "status": "clean" if len(anomalies) == 0 else "anomalies_detected"
        }


business_logic_auditor = BusinessLogicAuditorService()
