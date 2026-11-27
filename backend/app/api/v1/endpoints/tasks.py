import base64
import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Form, status, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.user import User
from app.core.security import get_current_user, check_rate_limit, check_maintenance_mode
from app.services.tasks.task_service import task_service

logger = logging.getLogger(__name__)
router = APIRouter()

MAX_IMAGE_SIZE_BYTES = 10 * 1024 * 1024  # 10 MB strict RAM budget
CHUNK_SIZE_BYTES = 64 * 1024  # 64 KB streaming buffer
ALLOWED_IMAGE_TYPES = {"image/jpeg", "image/png", "image/webp", "image/heic", "image/heif"}


class TaskStartRequest(BaseModel):
    telegram_id: Optional[int] = Field(default=None, description="Player Telegram ID")


class YouTubeVerifyRequest(BaseModel):
    telegram_id: Optional[int] = Field(default=None, description="Player Telegram ID")
    watched_seconds: int = Field(..., ge=1, description="Watched duration in seconds")


class TelegramVerifyRequest(BaseModel):
    telegram_id: Optional[int] = Field(default=None, description="Player Telegram ID")


class TimerVerifyRequest(BaseModel):
    telegram_id: Optional[int] = Field(default=None, description="Player Telegram ID")


@router.get("/")
async def list_tasks(
    response: Response,
    telegram_id: Optional[int] = Query(None, description="Player Telegram ID"),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Returns active tasks list with player's real-time completion state."""
    # Prevent aggressive iOS Safari and WebKit proxy caching
    response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, max-age=0"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"

    user = current_user
    if telegram_id is not None and telegram_id != current_user.telegram_id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Boshqa o'yinchi vazifalarini ko'rish taqiqlangan"
        )

    # Automatically seed tasks if none exist
    await task_service.seed_initial_tasks(db)
    tasks = await task_service.get_active_tasks_for_user(db, user.id)
    return {
        "success": True,
        "tasks": tasks,
        "user_balance": {
            "coins": user.coins,
            "bonus_spins": getattr(user, "bonus_spins", 0)
        }
    }


@router.post("/{task_id}/start")
async def start_task(
    task_id: int,
    payload: TaskStartRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """Starts a task and launches cooldown timer / link tracking."""
    if payload.telegram_id and payload.telegram_id != current_user.telegram_id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Boshqa o'yinchi nomidan vazifani boshlash taqiqlangan"
        )
    await check_maintenance_mode(db)
    res = await task_service.start_task(db, current_user.id, task_id)
    if not res.get("success"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=res.get("message"))
    return res


@router.post("/{task_id}/verify-telegram")
async def verify_telegram_membership(
    task_id: int,
    payload: TelegramVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    _rate_limit: bool = Depends(check_rate_limit(max_requests=10, window_seconds=60))
):
    """Instant Telegram channel / group membership verification via Bot API."""
    if payload.telegram_id and payload.telegram_id != current_user.telegram_id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Boshqa o'yinchi nomidan Telegram obunasini tasdiqlash taqiqlangan"
        )
    await check_maintenance_mode(db)
    res = await task_service.verify_telegram(db, current_user, task_id)
    if not res.get("success"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=res.get("message"))
    return res


@router.post("/{task_id}/verify-youtube")
async def verify_youtube_watch(
    task_id: int,
    payload: YouTubeVerifyRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    _rate_limit: bool = Depends(check_rate_limit(max_requests=10, window_seconds=60))
):
    """In-app verified YouTube watch duration validation."""
    if payload.telegram_id and payload.telegram_id != current_user.telegram_id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Boshqa o'yinchi nomidan videoni tasdiqlash taqiqlangan"
        )
    await check_maintenance_mode(db)
    res = await task_service.verify_youtube(db, current_user, task_id, payload.watched_seconds)
    if not res.get("success"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=res.get("message"))
    return res


@router.post("/{task_id}/verify-timer")
async def verify_timer_mission(
    task_id: int,
    payload: Optional[TimerVerifyRequest] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    _rate_limit: bool = Depends(check_rate_limit(max_requests=10, window_seconds=60))
):
    """Wait-timer mission verification endpoint."""
    if payload and payload.telegram_id and payload.telegram_id != current_user.telegram_id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Boshqa o'yinchi nomidan vazifani tasdiqlash taqiqlangan"
        )
    await check_maintenance_mode(db)
    res = await task_service.verify_timer(db, current_user, task_id)
    if not res.get("success"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=res.get("message"))
    return res


@router.post("/{task_id}/verify-screenshot")
async def verify_social_screenshot(
    task_id: int,
    telegram_id: Optional[int] = Form(None),
    language: str = Form("uz"),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    _rate_limit: bool = Depends(check_rate_limit(max_requests=5, window_seconds=60))
):
    """
    Upload and verify Instagram / TikTok follow/like screenshot via GPT-4o-mini Vision & pHash.
    """
    await check_maintenance_mode(db)
    if telegram_id is not None and telegram_id != current_user.telegram_id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Boshqa o'yinchi nomidan skrinshot yuklash taqiqlangan"
        )

    # 1. Content-Type security validation
    content_type = (file.content_type or "").lower().strip()
    if content_type and content_type not in ALLOWED_IMAGE_TYPES and not content_type.startswith("image/"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Faqat rasm fayllari (JPEG, PNG, WebP) qabul qilinadi."
        )

    # 2. Chunked streaming reading with 10MB memory guard (prevents RAM saturation & OOM crash)
    chunks = []
    total_size = 0
    while True:
        chunk = await file.read(CHUNK_SIZE_BYTES)
        if not chunk:
            break
        total_size += len(chunk)
        if total_size > MAX_IMAGE_SIZE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Yuklangan rasm hajmi 10 MB dan oshmasligi kerak."
            )
        chunks.append(chunk)

    image_bytes = b"".join(chunks)

    if not image_bytes or len(image_bytes) < 1024:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Yaroqsiz yoki juda kichik rasm fayli yuklandi (kamida 1 KB bo'lishi kerak)."
        )

    res = await task_service.verify_screenshot(
        db=db,
        user=current_user,
        task_id=task_id,
        image_bytes=image_bytes,
        language=language
    )

    if not res.get("success"):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=res.get("message"))

    return res
