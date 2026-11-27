from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.core.security import get_current_admin, require_permission, log_admin_action
from app.models.admin_user import AdminUser
from app.models.task import Task
from app.models.user_task import UserTask
from app.services.tasks.task_service import task_service, normalize_task_url, extract_youtube_video_id
from app.services.tasks.telegram_verifier import extract_telegram_chat_id

router = APIRouter()

_normalize_task_url = normalize_task_url


class TaskCreateSchema(BaseModel):
    title: str = Field(..., max_length=150)
    description: Optional[str] = Field(None, max_length=500)
    task_type: str = Field(..., description="telegram | youtube | instagram | tiktok | partner")
    action_type: str = Field("account_follow", description="account_follow | post_like | video_watch | channel_join")
    sponsor_name: Optional[str] = Field(None, max_length=128)
    verification_method: str = Field(..., description="telegram_bot | youtube_inapp | ai_screenshot | timer")
    target_url: str
    target_identifier: Optional[str] = None
    target_limit: int = Field(0, ge=0, description="Target completions limit (0=unlimited)")
    reward_coins: int = Field(500, ge=0)
    reward_spin_tickets: int = Field(1, ge=0)
    required_watch_seconds: int = Field(30, ge=5)
    timer_seconds: int = Field(25, ge=5)
    icon: str = Field("task_alt")
    badge_text: Optional[str] = None
    is_active: bool = True
    status: str = Field("active", description="active | queued | paused")
    is_auto_switch: bool = False
    queue_order: int = 0
    sort_order: int = 0


class TaskUpdateSchema(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    task_type: Optional[str] = None
    action_type: Optional[str] = None
    sponsor_name: Optional[str] = None
    verification_method: Optional[str] = None
    target_url: Optional[str] = None
    target_identifier: Optional[str] = None
    target_limit: Optional[int] = None
    reward_coins: Optional[int] = None
    reward_spin_tickets: Optional[int] = None
    required_watch_seconds: Optional[int] = None
    timer_seconds: Optional[int] = None
    icon: Optional[str] = None
    badge_text: Optional[str] = None
    is_active: Optional[bool] = None
    status: Optional[str] = None
    is_auto_switch: Optional[bool] = None
    queue_order: Optional[int] = None
    sort_order: Optional[int] = None


@router.get("/")
async def list_admin_tasks(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_tasks"))
):
    """List all tasks with completions statistics for administrators."""
    stmt = select(Task).order_by(Task.sort_order.asc(), Task.id.asc())
    res = await db.execute(stmt)
    tasks = res.scalars().all()

    # Get completion statistics per task
    stats_stmt = select(
        UserTask.task_id,
        func.count(UserTask.id).label("total_attempts"),
        func.count().filter(UserTask.status == "completed").label("completed_count")
    ).group_by(UserTask.task_id)
    stats_res = await db.execute(stats_stmt)
    stats_map = {row.task_id: {"total_attempts": row.total_attempts, "completed_count": row.completed_count} for row in stats_res.all()}

    output = []
    for t in tasks:
        s = stats_map.get(t.id, {"total_attempts": 0, "completed_count": 0})
        output.append({
            "id": t.id,
            "title": t.title,
            "description": t.description,
            "task_type": t.task_type,
            "verification_method": t.verification_method,
            "target_url": t.target_url,
            "target_identifier": t.target_identifier,
            "action_type": t.action_type,
            "sponsor_name": t.sponsor_name,
            "target_limit": t.target_limit,
            "current_completions": t.current_completions,
            "status": t.status,
            "is_auto_switch": t.is_auto_switch,
            "queue_order": t.queue_order,
            "reward_coins": t.reward_coins,
            "reward_spin_tickets": t.reward_spin_tickets,
            "required_watch_seconds": t.required_watch_seconds,
            "timer_seconds": t.timer_seconds,
            "icon": t.icon,
            "badge_text": t.badge_text,
            "is_active": t.is_active,
            "sort_order": t.sort_order,
            "total_attempts": s["total_attempts"],
            "completed_count": s["completed_count"]
        })

    return {"success": True, "tasks": output}


@router.post("/")
async def create_task(
    payload: TaskCreateSchema,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_tasks"))
):
    """Creates a new mission task."""
    data = payload.model_dump()
    task_type = data.get("task_type", "")
    data["target_url"] = _normalize_task_url(data.get("target_url", ""), task_type)
    if task_type == "telegram":
        raw_ident = data.get("target_identifier") or data.get("target_url", "")
        data["target_identifier"] = extract_telegram_chat_id(raw_ident)
    elif task_type == "youtube":
        raw_ident = data.get("target_identifier") or ""
        raw_url = data.get("target_url", "")
        extracted_yt = extract_youtube_video_id(raw_url, raw_ident)
        data["target_identifier"] = extracted_yt or raw_ident
        if extracted_yt or data.get("verification_method") == "youtube_inapp":
            data["action_type"] = "video_watch"
    elif task_type in ("instagram", "tiktok"):
        raw_ident = (data.get("target_identifier") or "").strip()
        raw_url = (data.get("target_url") or "").strip()
        if not raw_ident and raw_url:
            path_part = raw_url.split("?")[0].rstrip("/")
            raw_ident = path_part.split("/")[-1].lstrip("@")
        data["target_identifier"] = raw_ident.lstrip("@")
    task = Task(**data)
    db.add(task)
    await db.commit()
    await db.refresh(task)

    client_ip = request.client.host if request and request.client else None
    await log_admin_action(
        db=db,
        admin_id=admin.id,
        admin_name=admin.username,
        action="create_task",
        target=f"task:{task.id}",
        details={"title": task.title, "type": task.task_type},
        ip_address=client_ip
    )

    return {"success": True, "task_id": task.id, "message": "Vazifa muvaffaqiyatli yaratildi"}


@router.put("/{task_id}")
async def update_task(
    task_id: int,
    payload: TaskUpdateSchema,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_tasks"))
):
    """Updates an existing task."""
    stmt = select(Task).where(Task.id == task_id)
    res = await db.execute(stmt)
    task = res.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Vazifa topilmadi")

    data = payload.model_dump(exclude_unset=True)
    task_type = data.get("task_type") or getattr(task, "task_type", "")
    if "target_url" in data and data["target_url"]:
        data["target_url"] = _normalize_task_url(data["target_url"], task_type)
    if task_type == "telegram" and ("target_identifier" in data or "target_url" in data):
        raw_ident = data.get("target_identifier") or data.get("target_url") or task.target_url
        data["target_identifier"] = extract_telegram_chat_id(raw_ident)
    elif task_type == "youtube" and ("target_identifier" in data or "target_url" in data):
        raw_ident = data.get("target_identifier") or ""
        raw_url = data.get("target_url") or task.target_url
        extracted_yt = extract_youtube_video_id(raw_url, raw_ident)
        data["target_identifier"] = extracted_yt or raw_ident
        if extracted_yt or data.get("verification_method") == "youtube_inapp":
            data["action_type"] = "video_watch"
    elif task_type in ("instagram", "tiktok") and ("target_identifier" in data or "target_url" in data):
        raw_ident = (data.get("target_identifier") or getattr(task, "target_identifier", "") or "").strip()
        raw_url = (data.get("target_url") or getattr(task, "target_url", "") or "").strip()
        if not raw_ident and raw_url:
            path_part = raw_url.split("?")[0].rstrip("/")
            raw_ident = path_part.split("/")[-1].lstrip("@")
        data["target_identifier"] = raw_ident.lstrip("@")

    for k, v in data.items():
        setattr(task, k, v)

    await db.commit()

    client_ip = request.client.host if request and request.client else None
    await log_admin_action(
        db=db,
        admin_id=admin.id,
        admin_name=admin.username,
        action="update_task",
        target=f"task:{task.id}",
        details=payload.model_dump(exclude_unset=True),
        ip_address=client_ip
    )

    return {"success": True, "message": "Vazifa muvaffaqiyatli yangilandi"}


@router.delete("/{task_id}")
async def delete_task(
    task_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_tasks"))
):
    """Deletes a mission task."""
    stmt = select(Task).where(Task.id == task_id)
    res = await db.execute(stmt)
    task = res.scalar_one_or_none()
    if not task:
        raise HTTPException(status_code=404, detail="Vazifa topilmadi")

    await db.delete(task)
    await db.commit()

    client_ip = request.client.host if request and request.client else None
    await log_admin_action(
        db=db,
        admin_id=admin.id,
        admin_name=admin.username,
        action="delete_task",
        target=f"task:{task_id}",
        details={"title": task.title},
        ip_address=client_ip
    )

    return {"success": True, "message": "Vazifa muvaffaqiyatli o'chirildi"}


@router.post("/seed")
async def seed_default_tasks(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_tasks"))
):
    """Seeds initial PUBG Vanguard tasks."""
    count = await task_service.seed_initial_tasks(db)
    return {"success": True, "seeded_count": count, "message": f"{count} ta standart vazifalar kiritildi"}
