import re
import time
import hashlib
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List

from sqlalchemy import select, text, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.system_issue import SystemIssue
from app.models.user_bug_report import UserBugReport
from app.models.system_telemetry import SystemTelemetryConfig
from app.db.session import AsyncSessionLocal

logger = logging.getLogger("fxtdm.telemetry")

# Server boot timestamp for uptime calculation
SERVER_BOOT_TIME = time.time()

# Scrub sensitive patterns (tokens, passwords, api keys)
REDACT_REGEX = re.compile(
    r'(password|token|secret|authorization|api_key|auth)=([^\s&]+)',
    re.IGNORECASE
)


def scrub_sensitive_text(content: Optional[str]) -> str:
    """Mask sensitive tokens, passwords and authentication headers."""
    if not content:
        return ""
    return REDACT_REGEX.sub(r'\1=***REDACTED***', str(content))


class TelemetryService:
    """
    Centralized service for System Health, Real-time DB Telemetry,
    Autonomous Error Deduplication, and Server Billing Countdown.
    """

    @staticmethod
    def generate_issue_hash(error_type: str, error_message: str, stack_trace: Optional[str], endpoint: Optional[str]) -> str:
        """Create a deterministic MD5 fingerprint for grouping repeated errors."""
        # Extract the most relevant top/bottom frames of stack trace if available
        trace_key = ""
        if stack_trace:
            lines = [line.strip() for line in stack_trace.splitlines() if "File " in line]
            if lines:
                trace_key = lines[-1]  # The file and line number where error occurred
        
        raw_signature = f"{error_type}:{trace_key}:{endpoint or ''}:{error_message[:120]}"
        return hashlib.md5(raw_signature.encode("utf-8")).hexdigest()

    async def log_unhandled_exception(
        self,
        error: Exception,
        endpoint: Optional[str] = None,
        http_method: Optional[str] = None,
        severity: str = "P1",
        custom_notes: Optional[str] = None,
    ) -> Optional[int]:
        """
        Record or increment an unhandled exception into `system_issues`.
        Never raises exceptions to guarantee application stability.
        """
        try:
            import traceback
            error_type = type(error).__name__
            error_message = scrub_sensitive_text(str(error))
            stack_trace = scrub_sensitive_text(traceback.format_exc())
            
            # Auto-elevate severity for database or security exceptions
            lower_err = error_type.lower()
            if any(k in lower_err for k in ["database", "syntax", "connection", "operational", "integrity", "deadlock", "timeout", "dbapi"]):
                severity = "P0"

            issue_hash = self.generate_issue_hash(error_type, error_message, stack_trace, endpoint)
            title = f"{error_type}: {error_message[:120]}"

            async with AsyncSessionLocal() as session:
                # Check for existing open issue with the same fingerprint
                stmt = select(SystemIssue).where(SystemIssue.issue_hash == issue_hash)
                res = await session.execute(stmt)
                existing = res.scalar_one_or_none()

                if existing:
                    existing.occurrences_count += 1
                    existing.last_seen_at = datetime.utcnow()
                    if existing.status in ("fixed", "resolved", "ignored"):
                        existing.status = "open"  # Reopen if recurring
                    await session.commit()
                    logger.info(f"System issue incremented: hash={issue_hash} count={existing.occurrences_count}")
                    return existing.id
                else:
                    new_issue = SystemIssue(
                        issue_hash=issue_hash,
                        title=title,
                        error_type=error_type,
                        error_message=error_message,
                        stack_trace=stack_trace,
                        endpoint=endpoint,
                        http_method=http_method,
                        severity=severity,
                        status="open",
                        occurrences_count=1,
                        first_seen_at=datetime.utcnow(),
                        last_seen_at=datetime.utcnow(),
                        resolution_notes=custom_notes,
                    )
                    session.add(new_issue)
                    await session.commit()
                    logger.warning(f"New system issue registered: [{severity}] {title} (ID: {new_issue.id})")
                    return new_issue.id
        except Exception as log_err:
            logger.error(f"Failed to record system issue to telemetry: {log_err}")
            return None

    async def log_unhandled_ui_action(
        self,
        callback_data: str,
        user_id: int,
        username: Optional[str] = None,
        fsm_state: Optional[str] = None,
        message_text: Optional[str] = None,
        severity: str = "P2",
    ) -> Optional[int]:
        """
        Record or increment an unhandled UI button click or dead-end callback in Telegram bot.
        Extracts callback prefix and groups duplicate clicks seamlessly.
        """
        try:
            error_type = "UI_UNHANDLED_CALLBACK"
            # Normalize callback prefix (e.g., feed_type:suggestion -> feed_type)
            cb_prefix = callback_data.split(":")[0] if ":" in callback_data else callback_data[:32]
            title = f"Dead-End Button: '{callback_data[:60]}' (State: {fsm_state or 'None'})"
            error_message = (
                f"Foydalanuvchi @{username or user_id} bosgan '{callback_data}' tugmasi "
                f"uchun aktiv handler topilmadi. Joriy FSM holat: '{fsm_state or 'None'}'."
            )
            stack_trace = (
                f"Telegram Callback Dead-End Trace:\n"
                f"  Callback Data: {callback_data}\n"
                f"  FSM State: {fsm_state}\n"
                f"  User ID: {user_id}\n"
                f"  Username: {username}\n"
                f"  Screen Message Snippet: {repr(message_text[:120]) if message_text else 'N/A'}\n"
            )
            endpoint = f"tg://callback/{cb_prefix}"
            
            raw_signature = f"{error_type}:{cb_prefix}:{callback_data}:{fsm_state or 'None'}"
            issue_hash = hashlib.md5(raw_signature.encode("utf-8")).hexdigest()

            async with AsyncSessionLocal() as session:
                stmt = select(SystemIssue).where(SystemIssue.issue_hash == issue_hash)
                res = await session.execute(stmt)
                existing = res.scalar_one_or_none()

                if existing:
                    existing.occurrences_count += 1
                    existing.last_seen_at = datetime.utcnow()
                    if existing.status in ("fixed", "resolved", "ignored"):
                        existing.status = "open"
                    await session.commit()
                    logger.info(f"UI dead-end callback incremented: hash={issue_hash} count={existing.occurrences_count}")
                    return existing.id
                else:
                    new_issue = SystemIssue(
                        issue_hash=issue_hash,
                        title=title,
                        error_type=error_type,
                        error_message=error_message,
                        stack_trace=stack_trace,
                        endpoint=endpoint,
                        http_method="TG_CALLBACK",
                        severity=severity,
                        status="open",
                        occurrences_count=1,
                        first_seen_at=datetime.utcnow(),
                        last_seen_at=datetime.utcnow(),
                        resolution_notes=f"Auto-captured by Bot Fallback Watchdog. FSM State: {fsm_state or 'None'}",
                    )
                    session.add(new_issue)
                    await session.commit()
                    logger.warning(f"New UI dead-end callback registered: [{severity}] {title} (ID: {new_issue.id})")
                    return new_issue.id
        except Exception as log_err:
            logger.error(f"Failed to record UI dead-end to telemetry: {log_err}")
            return None

    async def log_client_runtime_error(
        self,
        error_message: str,
        stack_trace: Optional[str] = None,
        component: Optional[str] = "App",
        source_url: Optional[str] = None,
        device_info: Optional[Dict[str, Any]] = None,
        telegram_id: Optional[int] = None,
        severity: str = "P2",
    ) -> Optional[int]:
        """
        Record or increment a client-side runtime error (JS, WebGL, WebAudio, Svelte)
        from Telegram Mini App into `system_issues`.
        """
        try:
            error_type = "CLIENT_RUNTIME_ERROR"
            safe_msg = scrub_sensitive_text(error_message[:300])
            safe_component = scrub_sensitive_text(component or "App")
            title = f"Client Error ({safe_component}): {safe_msg[:80]}"
            
            # Format stack trace with device context
            dev_str = ", ".join([f"{k}={v}" for k, v in (device_info or {}).items() if v]) or "N/A"
            full_trace = (
                f"Mini App Client-Side Exception Trace:\n"
                f"  Component: {safe_component}\n"
                f"  Telegram ID: {telegram_id or 'Anonymous'}\n"
                f"  Source URL: {source_url or 'N/A'}\n"
                f"  Device Context: {dev_str}\n"
                f"  Error Message: {safe_msg}\n"
                f"--------------------------------------------------\n"
                f"{scrub_sensitive_text(stack_trace or 'No stack trace provided')}\n"
            )
            endpoint = f"frontend://{safe_component.lower().replace(' ', '_')}"
            
            raw_signature = f"{error_type}:{safe_component}:{safe_msg[:100]}"
            issue_hash = hashlib.md5(raw_signature.encode("utf-8")).hexdigest()

            async with AsyncSessionLocal() as session:
                stmt = select(SystemIssue).where(SystemIssue.issue_hash == issue_hash)
                res = await session.execute(stmt)
                existing = res.scalar_one_or_none()

                if existing:
                    existing.occurrences_count += 1
                    existing.last_seen_at = datetime.utcnow()
                    if existing.status in ("fixed", "resolved", "ignored"):
                        existing.status = "open"
                    await session.commit()
                    logger.info(f"Client runtime issue incremented: hash={issue_hash} count={existing.occurrences_count}")
                    return existing.id
                else:
                    new_issue = SystemIssue(
                        issue_hash=issue_hash,
                        title=title,
                        error_type=error_type,
                        error_message=safe_msg,
                        stack_trace=full_trace,
                        endpoint=endpoint,
                        http_method="CLIENT_JS",
                        severity=severity,
                        status="open",
                        occurrences_count=1,
                        first_seen_at=datetime.utcnow(),
                        last_seen_at=datetime.utcnow(),
                        resolution_notes=f"Auto-captured from Telegram Mini App ({safe_component}). Device: {dev_str[:80]}",
                    )
                    session.add(new_issue)
                    await session.commit()
                    logger.warning(f"New client runtime issue registered: [{severity}] {title} (ID: {new_issue.id})")
                    return new_issue.id
        except Exception as log_err:
            logger.error(f"Failed to record client runtime error to telemetry: {log_err}")
            return None

    async def get_or_create_config(self, session: AsyncSession) -> SystemTelemetryConfig:
        """Fetch or initialize default host telemetry configuration."""
        stmt = select(SystemTelemetryConfig).where(SystemTelemetryConfig.key == "primary_host")
        res = await session.execute(stmt)
        config = res.scalar_one_or_none()

        if not config:
            config = SystemTelemetryConfig(
                key="primary_host",
                service_name="Render & Supabase Pro/Free",
                monthly_cost_usd=7.0,
                billing_cycle_day=1,  # 1st of each month
                max_disk_mb=500.0,
                max_ram_mb=512.0,
                notify_admin_telegram_id=843508714,
                is_active=True
            )
            session.add(config)
            await session.commit()
            await session.refresh(config)
        return config

    def calculate_billing_countdown(self, cycle_day: int) -> Dict[str, Any]:
        """Calculate days remaining until next server billing date."""
        today = datetime.utcnow().date()
        year = today.year
        month = today.month

        # Target date in current month
        try:
            target_date = datetime(year, month, cycle_day).date()
        except ValueError:
            # Handle months with fewer days (e.g. Feb 30 -> Feb 28)
            target_date = datetime(year, month, 28).date()

        if today >= target_date:
            # Advance to next month
            if month == 12:
                next_month = 1
                next_year = year + 1
            else:
                next_month = month + 1
                next_year = year
            try:
                target_date = datetime(next_year, next_month, cycle_day).date()
            except ValueError:
                target_date = datetime(next_year, next_month, 28).date()

        days_remaining = (target_date - today).days
        return {
            "target_date": target_date.strftime("%Y-%m-%d"),
            "days_remaining": days_remaining,
            "needs_warning": days_remaining <= 3,
        }

    async def get_system_health_report(self, session: AsyncSession, bot_status: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        Produce complete, live DevOps telemetry for Secret Room HUD and Health Monitoring.
        """
        # 1. Measure DB ping latency
        t0 = time.perf_counter()
        db_alive = False
        try:
            await session.execute(text("SELECT 1"))
            db_alive = True
        except Exception:
            db_alive = False
        db_ping_ms = round((time.perf_counter() - t0) * 1000, 2)

        # 2. Measure DB Disk Usage & Active Connections
        db_size_mb = 0.0
        active_connections = 1
        is_postgres = session.bind and "postgresql" in str(session.bind.url)

        if is_postgres:
            try:
                res_size = await session.execute(text("SELECT pg_database_size(current_database());"))
                bytes_val = res_size.scalar() or 0
                db_size_mb = round(bytes_val / (1024 * 1024), 2)
            except Exception as e:
                logger.debug(f"pg_database_size query notice: {e}")

            try:
                res_conn = await session.execute(text("SELECT count(*) FROM pg_stat_activity WHERE datname = current_database();"))
                active_connections = res_conn.scalar() or 1
            except Exception as e:
                logger.debug(f"pg_stat_activity query notice: {e}")
        else:
            # SQLite fallback calculation
            try:
                res_pages = await session.execute(text("PRAGMA page_count;"))
                pages = res_pages.scalar() or 0
                res_p_size = await session.execute(text("PRAGMA page_size;"))
                p_size = res_p_size.scalar() or 4096
                db_size_mb = round((pages * p_size) / (1024 * 1024), 2)
            except Exception:
                db_size_mb = 1.0

        # 3. Read host telemetry configuration
        config = await self.get_or_create_config(session)
        billing_info = self.calculate_billing_countdown(config.billing_cycle_day)

        # 4. Open issues & pending user bug reports
        open_issues_count = 0
        p0_critical_count = 0
        try:
            stmt_issues = select(func.count(SystemIssue.id)).where(SystemIssue.status.in_(["open", "fixing", "triaged"]))
            res_issues = await session.execute(stmt_issues)
            open_issues_count = res_issues.scalar() or 0

            stmt_p0 = select(func.count(SystemIssue.id)).where(
                SystemIssue.status.in_(["open", "fixing", "triaged"]),
                SystemIssue.severity == "P0"
            )
            res_p0 = await session.execute(stmt_p0)
            p0_critical_count = res_p0.scalar() or 0
        except Exception as e:
            logger.debug(f"Issues count query notice: {e}")

        # 4.5. Breakdown of issues by Sentinel category
        category_counts = {
            "ui_callbacks": 0,
            "client_runtime": 0,
            "business_logic": 0,
            "backend_exceptions": 0,
        }
        try:
            stmt_cats = (
                select(SystemIssue.error_type, func.count(SystemIssue.id))
                .where(SystemIssue.status.in_(["open", "fixing", "triaged"]))
                .group_by(SystemIssue.error_type)
            )
            res_cats = await session.execute(stmt_cats)
            for err_t, cnt in res_cats.all():
                if err_t == "UI_UNHANDLED_CALLBACK":
                    category_counts["ui_callbacks"] += cnt
                elif err_t == "CLIENT_RUNTIME_ERROR":
                    category_counts["client_runtime"] += cnt
                elif err_t == "BUSINESS_LOGIC_ANOMALY":
                    category_counts["business_logic"] += cnt
                else:
                    category_counts["backend_exceptions"] += cnt
        except Exception as e:
            logger.debug(f"Category counts query notice: {e}")

        pending_bug_reports_count = 0
        try:
            stmt_bugs = select(func.count(UserBugReport.id)).where(UserBugReport.status == "pending")
            res_bugs = await session.execute(stmt_bugs)
            pending_bug_reports_count = res_bugs.scalar() or 0
        except Exception as e:
            logger.debug(f"User bug count query notice: {e}")

        # 5. Recent technical actions & fixes history (last 10)
        recent_fixes: List[Dict[str, Any]] = []
        try:
            stmt_recent = select(SystemIssue).order_by(desc(SystemIssue.last_seen_at)).limit(10)
            res_recent = await session.execute(stmt_recent)
            for item in res_recent.scalars().all():
                recent_fixes.append({
                    "id": item.id,
                    "title": item.title,
                    "error_type": item.error_type,
                    "severity": item.severity,
                    "status": item.status,
                    "occurrences": item.occurrences_count,
                    "resolved_by": item.resolved_by,
                    "resolved_at": item.resolved_at.isoformat() if item.resolved_at else None,
                    "last_seen_at": item.last_seen_at.isoformat() if item.last_seen_at else None,
                    "resolution_notes": item.resolution_notes,
                })
        except Exception as e:
            logger.debug(f"Recent fixes query notice: {e}")

        uptime_seconds = int(time.time() - SERVER_BOOT_TIME)

        return {
            "status": "healthy" if db_alive and p0_critical_count == 0 else "degraded",
            "server": {
                "uptime_seconds": uptime_seconds,
                "uptime_human": f"{uptime_seconds // 3600}h {(uptime_seconds % 3600) // 60}m {uptime_seconds % 60}s",
                "boot_time": datetime.fromtimestamp(SERVER_BOOT_TIME).isoformat(),
                "environment": "production" if is_postgres else "development",
            },
            "database": {
                "connected": db_alive,
                "engine": "PostgreSQL (Supabase)" if is_postgres else "SQLite",
                "ping_ms": db_ping_ms,
                "size_mb": db_size_mb,
                "max_disk_mb": config.max_disk_mb,
                "disk_usage_percent": round((db_size_mb / config.max_disk_mb) * 100, 2) if config.max_disk_mb > 0 else 0,
                "active_connections": active_connections,
            },
            "billing": {
                "service_name": config.service_name,
                "monthly_cost_usd": config.monthly_cost_usd,
                "cycle_day": config.billing_cycle_day,
                "next_payment_date": billing_info["target_date"],
                "days_remaining": billing_info["days_remaining"],
                "needs_warning": billing_info["needs_warning"],
                "notify_admin_telegram_id": config.notify_admin_telegram_id,
            },
            "issues": {
                "open_count": open_issues_count,
                "p0_critical_count": p0_critical_count,
                "pending_user_reports": pending_bug_reports_count,
                "categories": category_counts,
            },
            "bot": bot_status or {},
            "recent_fixes": recent_fixes,
        }

    async def reward_bug_reporter(
        self,
        report_id: int,
        reward_coins: int = 100,
        reward_spins: int = 1,
        reward_type: Optional[str] = "bug_bounty",
        admin_notes: Optional[str] = None,
        bot=None,
        db: Optional[AsyncSession] = None,
    ) -> Dict[str, Any]:
        """
        Phase 5: Bug / Idea Bounty reward engine.
        Atomically grants coins & spins to the user who reported a confirmed bug or great idea,
        and dispatches celebratory Telegram message.
        Protected with Row-Level Locking (SELECT ... FOR UPDATE) against concurrency race-conditions.
        """
        from app.models.user import User

        async def _execute_reward(session: AsyncSession) -> Dict[str, Any]:
            stmt = select(UserBugReport).where(UserBugReport.id == report_id)
            # Try PostgreSQL row lock (SELECT FOR UPDATE) to prevent concurrent double-granting
            try:
                res = await session.execute(stmt.with_for_update())
            except Exception:
                res = await session.execute(stmt)

            report = res.scalar_one_or_none()
            if not report:
                return {"success": False, "error": "Hisobot topilmadi."}

            if report.reward_granted:
                return {"success": False, "error": "Ushbu hisobot bo'yicha mukofot allaqachon berilgan."}

            # Find and lock user row
            user = None
            if report.telegram_id:
                stmt_user = select(User).where(User.telegram_id == report.telegram_id)
                try:
                    res_user = await session.execute(stmt_user.with_for_update())
                except Exception:
                    res_user = await session.execute(stmt_user)
                user = res_user.scalar_one_or_none()

            if user:
                user.coins = (user.coins or 0) + reward_coins
                user.lifetime_coins = (user.lifetime_coins or 0) + reward_coins
                user.bonus_spins = (user.bonus_spins or 0) + reward_spins

            report.reward_granted = True
            report.reward_type = reward_type or "bug_bounty"
            report.reward_coins = reward_coins
            report.reward_spins = reward_spins
            report.status = "resolved"
            report.resolved_at = datetime.utcnow()
            if admin_notes:
                report.admin_notes = admin_notes

            await session.commit()
            return {"success": True, "report": report}

        if db is not None:
            exec_res = await _execute_reward(db)
        else:
            async with AsyncSessionLocal() as session:
                exec_res = await _execute_reward(session)

        if not exec_res.get("success"):
            return exec_res

        report = exec_res["report"]

        # Dispatch celebratory notification to player
        if bot and report.telegram_id:
            is_idea = reward_type == "idea_bounty" or report.report_type == "suggestion"
            is_compensation = reward_type == "compensation" or report.report_type == "complaint"

            if is_compensation:
                title_badge = "🛡️ <b>HISOBINGIZGA KOMPENSATSIYA O'TKAZILDI!</b>"
                action_desc = "yuborgan murojaatingiz ma'muriyat tomonidan ko'rib chiqilib, hisobingizga kompensatsiya taqdim etildi!"
            elif is_idea:
                title_badge = "💡 <b>TABRIKLAYMIZ! IDEA BOUNTY MUKOFOTI!</b>"
                action_desc = "yuborgan ajoyib taklif va g'oyangiz ma'muriyat tomonidan tasdiqlandi va qabul qilindi!"
            else:
                title_badge = "🎁 <b>TABRIKLAYMIZ! BUG BOUNTY MUKOFOTI!</b>"
                action_desc = "yuborgan <b>#" + str(report.id) + "</b> sonli xatolik hisoboti texnik guruhimiz tomonidan tasdiqlandi va muvaffaqiyatli bartaraf etildi!"
            
            celebration_msg = (
                f"{title_badge}\n\n"
                f"Hurmatli o'yinchi, siz {action_desc}\n\n"
                f"Tizimimizni rivojlantirishga qo'shgan hissangiz uchun hisobingizga:\n"
                f"🪙 <b>+{reward_coins} FX Coins</b>\n"
            )
            if reward_spins > 0:
                celebration_msg += f"🎡 <b>+{reward_spins} Bonus Omad Spini</b>\n"
            celebration_msg += (
                f"taqdim etildi!\n\n"
                f"<i>FX ARENA da faol bo'ling va sovrinlarni yutib oling! 🚀</i>"
            )
            try:
                await bot.send_message(
                    chat_id=report.telegram_id,
                    text=celebration_msg,
                    parse_mode="HTML"
                )
                logger.info(f"Bounty celebration dispatched to player {report.telegram_id}.")
            except Exception as e:
                logger.warning(f"Could not send bounty message to player: {e}")

        return {
            "success": True,
            "report_id": report.id,
            "reward_coins": reward_coins,
            "reward_spins": reward_spins,
            "player_telegram_id": report.telegram_id,
        }


# Singleton instance
telemetry_service = TelemetryService()
