import html
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Depends, HTTPException, status, Query, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from app.db.session import get_db
from app.core.security import require_secret_room_access, log_admin_action
from app.models.admin_user import AdminUser
from app.models.system_issue import SystemIssue
from app.models.system_telemetry import SystemTelemetryConfig
from app.services.telemetry_service import telemetry_service
from app.core.config import settings

router = APIRouter()


class BillingConfigUpdateRequest(BaseModel):
    monthly_cost_usd: Optional[float] = Field(None, ge=0.0)
    billing_cycle_day: Optional[int] = Field(None, ge=1, le=31)
    max_disk_mb: Optional[float] = Field(None, ge=10.0)
    max_ram_mb: Optional[float] = Field(None, ge=64.0)
    notify_admin_telegram_id: Optional[int] = None
    service_name: Optional[str] = None


class IssueStatusUpdateRequest(BaseModel):
    status: str = Field(..., pattern="^(open|triaged|fixing|fixed|ignored)$")
    resolution_notes: Optional[str] = None
    git_branch: Optional[str] = None
    git_commit: Optional[str] = None


@router.get("/status", summary="Real-time DevOps Telemetry HUD")
async def get_system_telemetry_status(
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access),
):
    """
    Returns live system telemetry for Secret Room:
    - Server Uptime & RAM status
    - Supabase DB ping, size, and connection pool
    - Billing countdown and days left until payment
    - Open bug counts and recent technical fixes
    """
    bot_status = getattr(request.app.state, "bot_status", {})
    report = await telemetry_service.get_system_health_report(db, bot_status=bot_status)
    return report


@router.patch("/billing-config", summary="Update Server Billing & Telemetry Config")
async def update_billing_telemetry_config(
    payload: BillingConfigUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access),
):
    """Update server monthly payment schedule and warning threshold settings."""
    config = await telemetry_service.get_or_create_config(db)

    if payload.monthly_cost_usd is not None:
        config.monthly_cost_usd = payload.monthly_cost_usd
    if payload.billing_cycle_day is not None:
        config.billing_cycle_day = payload.billing_cycle_day
    if payload.max_disk_mb is not None:
        config.max_disk_mb = payload.max_disk_mb
    if payload.max_ram_mb is not None:
        config.max_ram_mb = payload.max_ram_mb
    if payload.notify_admin_telegram_id is not None:
        config.notify_admin_telegram_id = payload.notify_admin_telegram_id
    if payload.service_name is not None:
        config.service_name = payload.service_name

    await db.commit()
    await db.refresh(config)

    # Audit log
    await log_admin_action(
        session=db,
        admin_id=admin.id,
        action="UPDATE_BILLING_CONFIG",
        target_type="system_telemetry_configs",
        target_id=str(config.id),
        details={
            "monthly_cost_usd": config.monthly_cost_usd,
            "billing_cycle_day": config.billing_cycle_day,
            "notify_admin_telegram_id": config.notify_admin_telegram_id,
        },
        ip_address=request.client.host if request.client else None,
    )

    return {
        "success": True,
        "message": "Server to'lov va telemetriya parametrlari yangilandi.",
        "config": {
            "service_name": config.service_name,
            "monthly_cost_usd": config.monthly_cost_usd,
            "billing_cycle_day": config.billing_cycle_day,
            "notify_admin_telegram_id": config.notify_admin_telegram_id,
        }
    }


@router.post("/billing-alert/test", summary="Trigger Test Server Billing Alert to Head Admin")
async def trigger_test_billing_alert(
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access),
):
    """Manually dispatch a test billing alert to Head Admin (843508714) to verify delivery."""
    from app.services.billing_alert_service import billing_alert_service
    from app.bot.bot import bot

    res = await billing_alert_service.check_and_send_alert(bot=bot, force=True)
    return {
        "success": res.get("alert_sent", False),
        "details": res,
    }


@router.get("/issues", summary="List System Issues & Crashes")
async def list_system_issues(
    status_filter: Optional[str] = Query(None, alias="status"),
    severity_filter: Optional[str] = Query(None, alias="severity"),
    limit: int = Query(25, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access),
):
    """List system issues with severity and status filters for DevOps auditing."""
    query = select(SystemIssue)
    if status_filter:
        query = query.where(SystemIssue.status == status_filter)
    if severity_filter:
        query = query.where(SystemIssue.severity == severity_filter)

    query = query.order_by(desc(SystemIssue.last_seen_at)).offset(offset).limit(limit)
    res = await db.execute(query)
    issues = res.scalars().all()

    return {
        "count": len(issues),
        "items": [
            {
                "id": it.id,
                "title": it.title,
                "error_type": it.error_type,
                "error_message": it.error_message,
                "endpoint": it.endpoint,
                "http_method": it.http_method,
                "severity": it.severity,
                "status": it.status,
                "occurrences": it.occurrences_count,
                "first_seen_at": it.first_seen_at.isoformat(),
                "last_seen_at": it.last_seen_at.isoformat(),
                "resolved_at": it.resolved_at.isoformat() if it.resolved_at else None,
                "resolved_by": it.resolved_by,
                "resolution_notes": it.resolution_notes,
                "git_branch": it.git_branch,
                "git_commit": it.git_commit,
            }
            for it in issues
        ]
    }


@router.patch("/issues/{issue_id}", summary="Resolve or Update System Issue Status")
async def update_issue_status(
    issue_id: int,
    payload: IssueStatusUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access),
):
    """Mark an issue as fixed, triaged or ignored."""
    stmt = select(SystemIssue).where(SystemIssue.id == issue_id)
    res = await db.execute(stmt)
    issue = res.scalar_one_or_none()
    if not issue:
        raise HTTPException(status_code=404, detail="Xatolik topilmadi.")

    issue.status = payload.status
    if payload.resolution_notes:
        issue.resolution_notes = payload.resolution_notes
    if payload.git_branch:
        issue.git_branch = payload.git_branch
    if payload.git_commit:
        issue.git_commit = payload.git_commit

    if payload.status == "fixed":
        from datetime import datetime
        issue.resolved_at = datetime.utcnow()
        issue.resolved_by = f"admin:{admin.telegram_id}"

    await db.commit()
    await db.refresh(issue)

    return {
        "success": True,
        "message": f"Xatolik #{issue.id} holati '{issue.status}' ga o'zgartirildi.",
        "issue_id": issue.id,
        "status": issue.status,
    }


@router.post("/self-healing/preflight-checks", summary="Run Gate 2 Sanity & Preflight Checks")
async def run_self_healing_preflight_checks(
    check_frontend: bool = Query(False),
    admin: AdminUser = Depends(require_secret_room_access),
):
    """Run Python syntax compilation and static diff checks."""
    from app.services.self_healing_service import self_healing_service
    res = await self_healing_service.run_preflight_checks(check_frontend=check_frontend)
    return res


@router.post("/self-healing/propose/{issue_id}", summary="Gate 3: Dispatch Fix Proposal to Head Admin (843508714)")
async def propose_fix_to_head_admin(
    issue_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access),
):
    """Run Gate 2 checks and dispatch Gate 3 One-Tap approval proposal to Head Admin."""
    from app.services.self_healing_service import self_healing_service
    from app.bot.bot import bot

    stmt = select(SystemIssue).where(SystemIssue.id == issue_id)
    res = await db.execute(stmt)
    issue = res.scalar_one_or_none()
    if not issue:
        raise HTTPException(status_code=404, detail="Xatolik topilmadi.")

    # 1. Run GEMINI-aware root cause analysis
    diagnosis = await self_healing_service.diagnose_root_cause(issue)

    # 2. Run Gate 2 preflight checks
    preflight = await self_healing_service.run_preflight_checks()
    if not preflight["passed"]:
        return {
            "success": False,
            "error": "Gate 2 Preflight checks muvaffaqiyatsiz bo'ldi! Kod xavfsiz emas.",
            "checks": preflight["checks_log"],
            "diagnosis": diagnosis
        }

    # 3. Dispatch proposal to Head Admin (843508714)
    dispatched = await self_healing_service.dispatch_proposal_to_head_admin(
        issue_id=issue.id,
        title=issue.title,
        files_changed=preflight.get("changed_files", []),
        diff_stats="Surgical diff check: pass",
        diagnosis=diagnosis,
        bot=bot
    )

    return {
        "success": dispatched,
        "message": "Taklif Bosh Adminga (843508714) yuborildi." if dispatched else "Bot orqali taklif yuborib bo'lmadi.",
        "checks": preflight["checks_log"],
        "diagnosis": diagnosis
    }


class BugReportRewardRequest(BaseModel):
    reward_type: Optional[str] = "bug_bounty"
    reward_coins: int = Field(100, ge=0)
    reward_spins: int = Field(1, ge=0)
    admin_notes: Optional[str] = None


class BugReportReplyRequest(BaseModel):
    reply_text: str = Field(..., min_length=2)
    status: Optional[str] = "in_review"


class BugReportStatusUpdateRequest(BaseModel):
    status: str = Field(..., pattern="^(pending|in_review|resolved|plan_approved|rejected|duplicate)$")
    admin_notes: Optional[str] = None
    notify_user: bool = True


@router.get("/bug-reports", summary="List User Bug Reports & Feedback Hub")
async def list_user_bug_reports(
    type_filter: Optional[str] = Query(None, alias="type"),
    status_filter: Optional[str] = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access),
):
    """List player submitted feedback, suggestions, and bug reports for admin review and bounty reward."""
    from app.models.user_bug_report import UserBugReport
    from app.models.user import User

    stmt = (
        select(UserBugReport, User.username, User.first_name)
        .outerjoin(User, User.telegram_id == UserBugReport.telegram_id)
    )
    if type_filter and type_filter != "all":
        stmt = stmt.where(UserBugReport.report_type == type_filter)
    if status_filter and status_filter != "all":
        stmt = stmt.where(UserBugReport.status == status_filter)

    stmt = stmt.order_by(desc(UserBugReport.created_at)).offset(offset).limit(limit)
    res = await db.execute(stmt)
    rows = res.all()

    items = []
    for rep, uname, fname in rows:
        resolved_screenshot_url = rep.screenshot_url or (f"/system/bug-reports/{rep.id}/media/screenshot" if rep.screenshot_file_id else None)
        resolved_voice_url = f"/system/bug-reports/{rep.id}/media/voice" if rep.voice_file_id else None

        items.append({
            "id": rep.id,
            "user_id": rep.user_id,
            "telegram_id": rep.telegram_id,
            "username": uname,
            "first_name": fname,
            "report_type": rep.report_type or "bug",
            "category": rep.category,
            "description": rep.description,
            "screenshot_file_id": rep.screenshot_file_id,
            "screenshot_url": resolved_screenshot_url,
            "voice_file_id": rep.voice_file_id,
            "voice_url": resolved_voice_url,
            "has_screenshot": bool(rep.screenshot_file_id or rep.screenshot_url),
            "has_voice": bool(rep.voice_file_id),
            "device_info": rep.device_info,
            "status": rep.status,
            "reward_granted": rep.reward_granted,
            "reward_type": rep.reward_type,
            "reward_coins": rep.reward_coins,
            "reward_spins": rep.reward_spins,
            "admin_notes": rep.admin_notes,
            "admin_reply_text": rep.admin_reply_text,
            "admin_replied_by": rep.admin_replied_by,
            "replied_at": rep.replied_at.isoformat() if rep.replied_at else None,
            "created_at": rep.created_at.isoformat() if rep.created_at else None,
            "resolved_at": rep.resolved_at.isoformat() if rep.resolved_at else None,
        })

    # Calculate total count for accurate server-side pagination
    from sqlalchemy import func
    count_stmt = select(func.count(UserBugReport.id))
    if type_filter and type_filter != "all":
        count_stmt = count_stmt.where(UserBugReport.report_type == type_filter)
    if status_filter and status_filter != "all":
        count_stmt = count_stmt.where(UserBugReport.status == status_filter)
    count_res = await db.execute(count_stmt)
    total_count = count_res.scalar() or 0

    return {
        "count": len(items),
        "total": total_count,
        "items": items
    }


@router.post("/bug-reports/{report_id}/reply", summary="Send Admin Reply to Player via Telegram")
async def reply_to_user_bug_report(
    report_id: int,
    payload: BugReportReplyRequest,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access),
):
    """Secret Room Web Admin sends direct two-way reply to player via Telegram."""
    from datetime import datetime
    from app.models.user_bug_report import UserBugReport
    from app.bot.bot import bot

    stmt = select(UserBugReport).where(UserBugReport.id == report_id)
    res = await db.execute(stmt)
    report = res.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Murojaat topilmadi.")

    report.admin_reply_text = payload.reply_text
    report.admin_replied_by = getattr(admin, "telegram_id", None) or 843508714
    report.replied_at = datetime.utcnow()
    if payload.status:
        report.status = payload.status

    await db.commit()

    # Send DM via bot to player with HTML sanitization
    dm_sent = False
    if report.telegram_id and bot:
        type_title = "Taklifingiz" if report.report_type == "suggestion" else ("Shikoyatingiz" if report.report_type == "complaint" else "Murojaatingiz")
        safe_reply_text = html.escape(payload.reply_text)
        dm_text = (
            f"📨 <b>FX ARENA MA'MURIYATI JAVOBI</b>\n\n"
            f"Hurmatli o'yinchi, sizning <b>#{report.id}</b>-sonli {type_title.lower()}ga ma'muriyat javob berdi:\n\n"
            f"💬 <i>\"{safe_reply_text}\"</i>\n\n"
            f"E'tiboringiz va yordamingiz uchun katta rahmat! 🤝"
        )
        try:
            await bot.send_message(chat_id=report.telegram_id, text=dm_text, parse_mode="HTML")
            dm_sent = True
        except Exception:
            pass

    delivery_suffix = " va o'yinchiga yetkazildi" if dm_sent else ""
    return {
        "success": True,
        "message": f"Murojaat #{report.id} ga javob muvaffaqiyatli saqlandi{delivery_suffix}.",
        "dm_sent": dm_sent
    }


@router.patch("/bug-reports/{report_id}/status", summary="Update Bug/Feedback Status")
async def update_user_bug_report_status(
    report_id: int,
    payload: BugReportStatusUpdateRequest,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access),
):
    """Update report status and optionally dispatch informational DM to reporter."""
    from datetime import datetime
    from app.models.user_bug_report import UserBugReport
    from app.bot.bot import bot

    stmt = select(UserBugReport).where(UserBugReport.id == report_id)
    res = await db.execute(stmt)
    report = res.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Murojaat topilmadi.")

    report.status = payload.status
    if payload.admin_notes:
        report.admin_notes = payload.admin_notes
    if payload.status in ("resolved", "plan_approved"):
        report.resolved_at = datetime.utcnow()

    await db.commit()

    dm_sent = False
    # Optional DM notification
    if payload.notify_user and report.telegram_id and bot:
        status_msgs = {
            "resolved": "🟢 Ko'rib chiqildi va to'liq hal etildi!",
            "plan_approved": "🚀 Qabul qilindi va tizimni rivojlantirish rejasiga (Roadmap) kiritildi!",
            "rejected": "O'rganib chiqildi, ammo ayni paytda amalga oshirish imkoni yo'q deb topildi.",
            "duplicate": "👥 Ushbu murojaat boshqa o'yinchi tomonidan allaqachon ma'lum qilingan va jamoamiz bu ustida ishlamoqda. Yordamingiz uchun rahmat!"
        }
        if payload.status in status_msgs:
            admin_note_suffix = f"\n\n💬 <b>Izoh:</b> <i>{html.escape(payload.admin_notes)}</i>" if payload.admin_notes else ""
            notify_text = (
                f"ℹ️ <b>MUROJAAT HOLATI YANGILANDI (#{report.id})</b>\n\n"
                f"Holat: <b>{status_msgs[payload.status]}</b>"
                f"{admin_note_suffix}\n\n"
                f"FX ARENA loyihasini qo'llab-quvvatlayotganingiz uchun tashakkur!"
            )
            try:
                await bot.send_message(chat_id=report.telegram_id, text=notify_text, parse_mode="HTML")
                dm_sent = True
            except Exception:
                dm_sent = False

    return {
        "success": True,
        "message": f"Murojaat #{report.id} holati '{payload.status}' ga o'zgartirildi.",
        "status": report.status,
        "dm_sent": dm_sent
    }


@router.get("/bug-reports/{report_id}/media/{media_type}", summary="Securely Stream Bug/Feedback Screenshot or Voice Note")
async def stream_bug_report_media(
    report_id: int,
    media_type: str,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access),
):
    """
    Securely proxy and stream user screenshot photo or voice note from Telegram.
    Hides bot token completely from client/browser.
    """
    import httpx
    from app.models.user_bug_report import UserBugReport
    from app.bot.bot import bot

    stmt = select(UserBugReport).where(UserBugReport.id == report_id)
    res = await db.execute(stmt)
    report = res.scalar_one_or_none()
    if not report:
        raise HTTPException(status_code=404, detail="Murojaat topilmadi.")

    file_id = None
    default_mime = "application/octet-stream"
    if media_type == "screenshot":
        file_id = report.screenshot_file_id
        default_mime = "image/jpeg"
    elif media_type == "voice":
        file_id = report.voice_file_id
        default_mime = "audio/ogg"
    else:
        raise HTTPException(status_code=400, detail="Noto'g'ri media parametri.")

    if not file_id:
        raise HTTPException(status_code=404, detail="Ushbu murojaatda media mavjud emas.")

    try:
        tg_file = await bot.get_file(file_id)
        if not tg_file.file_path:
            raise HTTPException(status_code=404, detail="Fayl Telegram serverida topilmadi.")

        download_url = f"https://api.telegram.org/file/bot{bot.token}/{tg_file.file_path}"

        async def stream_generator():
            async with httpx.AsyncClient(timeout=30.0) as client:
                async with client.stream("GET", download_url) as tg_stream:
                    async for chunk in tg_stream.aiter_bytes():
                        yield chunk

        return StreamingResponse(stream_generator(), media_type=default_mime)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Telegram media faylini yuklab bo'lmadi: {str(e)}")


@router.post("/bug-reports/{report_id}/reward", summary="Grant Bounty Reward to Player")
async def grant_bug_bounty_reward(
    report_id: int,
    payload: BugReportRewardRequest,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_secret_room_access),
):
    """Phase 5: Confirm bug/idea and reward reporter with coins and bonus spins."""
    from app.services.telemetry_service import telemetry_service
    from app.bot.bot import bot

    res = await telemetry_service.reward_bug_reporter(
        report_id=report_id,
        reward_coins=payload.reward_coins,
        reward_spins=payload.reward_spins,
        reward_type=payload.reward_type,
        admin_notes=payload.admin_notes,
        bot=bot,
        db=db
    )

    if not res.get("success"):
        raise HTTPException(status_code=400, detail=res.get("error", "Mukofotlashda xatolik"))

    return {
        "success": True,
        "message": f"O'yinchiga +{payload.reward_coins} tanga va +{payload.reward_spins} spin mukofoti taqdim etildi!",
        "details": res
    }


class FeedbackRoutingSettingsRequest(BaseModel):
    notify_bugs: Optional[bool] = None
    notify_suggestions: Optional[bool] = None
    notify_complaints: Optional[bool] = None


@router.get("/feedback/routing-settings", summary="Get Feedback & Alert Routing Policy")
async def get_feedback_routing_settings(
    admin: AdminUser = Depends(require_secret_room_access)
):
    """Returns the live notification routing configuration."""
    return {
        "head_admin_id": 843508714,
        "notify_bugs": getattr(settings, "NOTIFY_ADMIN_ON_BUGS", True),
        "notify_suggestions": getattr(settings, "NOTIFY_ADMIN_ON_SUGGESTIONS", False),
        "notify_complaints": getattr(settings, "NOTIFY_ADMIN_ON_COMPLAINTS", False),
        "support_chat_id": getattr(settings, "SUPPORT_CHAT_ID", None),
    }


@router.patch("/feedback/routing-settings", summary="Update Feedback & Alert Routing Policy")
async def update_feedback_routing_settings(
    payload: FeedbackRoutingSettingsRequest,
    admin: AdminUser = Depends(require_secret_room_access)
):
    """Dynamically toggle notification routing flags."""
    if payload.notify_bugs is not None:
        settings.NOTIFY_ADMIN_ON_BUGS = payload.notify_bugs
    if payload.notify_suggestions is not None:
        settings.NOTIFY_ADMIN_ON_SUGGESTIONS = payload.notify_suggestions
    if payload.notify_complaints is not None:
        settings.NOTIFY_ADMIN_ON_COMPLAINTS = payload.notify_complaints

    return {
        "success": True,
        "notify_bugs": settings.NOTIFY_ADMIN_ON_BUGS,
        "notify_suggestions": settings.NOTIFY_ADMIN_ON_SUGGESTIONS,
        "notify_complaints": settings.NOTIFY_ADMIN_ON_COMPLAINTS,
    }


class ClientTelemetryReport(BaseModel):
    error_message: str = Field(..., max_length=1000)
    stack_trace: Optional[str] = Field(None, max_length=5000)
    component: Optional[str] = Field("App", max_length=128)
    source_url: Optional[str] = Field(None, max_length=256)
    device_info: Optional[Dict[str, Any]] = None
    telegram_id: Optional[int] = None
    severity: Optional[str] = Field("P2", pattern="^(P0|P1|P2|P3)$")


@router.post("/client-telemetry", summary="Collect Mini App & Client-Side Runtime Errors")
async def report_client_telemetry(payload: ClientTelemetryReport):
    """
    Public telemetry ingest endpoint for Telegram Mini App and Frontend runtime errors.
    Automatically scrubbed, deduplicated, and logged into `system_issues`.
    """
    issue_id = await telemetry_service.log_client_runtime_error(
        error_message=payload.error_message,
        stack_trace=payload.stack_trace,
        component=payload.component,
        source_url=payload.source_url,
        device_info=payload.device_info,
        telegram_id=payload.telegram_id,
        severity=payload.severity or "P2",
    )
    return {"success": True, "issue_id": issue_id}


@router.post("/business-logic-audit", summary="Run Autonomous Business Logic & Economy Integrity Audit")
async def run_business_logic_audit(
    auto_fix: bool = Query(False),
    admin: AdminUser = Depends(require_secret_room_access),
):
    """
    Audits Coins, Energy, Spins, and Cards against GEMINI.md rules.
    Detects anomalies and optionally auto-corrects them.
    """
    from app.services.business_logic_auditor import business_logic_auditor
    report = await business_logic_auditor.run_audit(auto_fix=auto_fix)
    return report


@router.post("/self-healing/diagnose/{issue_id}", summary="Gate 1.5: AI Root Cause Analysis with GEMINI.md")
async def diagnose_issue_with_gemini(
    issue_id: int,
    admin: AdminUser = Depends(require_secret_room_access),
):
    """Run autonomous root cause analysis against GEMINI.md rules on any system issue."""
    from app.services.self_healing_service import self_healing_service
    res = await self_healing_service.diagnose_and_triage_issue(issue_id)
    if not res.get("success"):
        raise HTTPException(status_code=404, detail=res.get("error", "Xatolik topilmadi"))
    return res
