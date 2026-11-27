import base64
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from typing import Optional
from sqlalchemy.ext.asyncio import AsyncSession

from app.schemas.ai import (
    AIChatRequest,
    AIChatResponse,
    AICoachStatusResponse,
    VisionVerifyRequest,
    VisionVerifyResponse,
)
from app.db.session import get_db
from app.models.user import User
from app.core.security import get_current_user, check_rate_limit
from app.services.ai.deepseek_service import deepseek_referee_service
from app.services.ai.openai_vision_service import openai_vision_service

router = APIRouter()


@router.get("/coach-status", response_model=AICoachStatusResponse)
async def get_ai_coach_status(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Get current user's tactical coach daily query allowance and reset status.
    """
    now = datetime.utcnow()
    # Daily midnight reset check
    if (
        current_user.daily_coach_queries_reset_at is None
        or current_user.daily_coach_queries_reset_at.date() < now.date()
    ):
        current_user.daily_coach_queries_count = 0
        current_user.daily_coach_queries_reset_at = now
        await db.commit()

    is_unlimited = (current_user.telegram_id == 843508714 or current_user.role == "admin")
    used = current_user.daily_coach_queries_count or 0
    max_limit = 5
    queries_left = 999 if is_unlimited else max(0, max_limit - used)

    return AICoachStatusResponse(
        daily_limit=max_limit,
        queries_used=used,
        queries_left=queries_left,
        is_unlimited=is_unlimited,
        can_ask=is_unlimited or (queries_left > 0)
    )


@router.post("/chat", response_model=AIChatResponse)
async def chat_with_referee_ai(
    payload: AIChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    _rate_limit: bool = Depends(check_rate_limit(max_requests=25, window_seconds=60))
):
    """
    Direct chat endpoint with DeepSeek AI (Chief Referee or Tactical Coach mode).
    Protected: Requires authenticated user and rate limited.
    """
    if not payload.message.strip():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Xabar bo'sh bo'lishi mumkin emas."
        )

    history_payload = [h.model_dump() for h in payload.history] if payload.history else None
    user_tg_id = current_user.telegram_id or payload.telegram_id
    req_mode = payload.mode or "referee"
    is_unlimited = (current_user.telegram_id == 843508714 or current_user.role == "admin")

    # Enforce Daily 5-Query limit for Tactical Coach mode
    if req_mode == "coach" and not is_unlimited:
        now = datetime.utcnow()
        if (
            current_user.daily_coach_queries_reset_at is None
            or current_user.daily_coach_queries_reset_at.date() < now.date()
        ):
            current_user.daily_coach_queries_count = 0
            current_user.daily_coach_queries_reset_at = now

        if (current_user.daily_coach_queries_count or 0) >= 5:
            return AIChatResponse(
                response=(
                    "⚠️ **Bugungi kunlik 5 ta kouch maslahati limitingiz tugadi!**\n\n"
                    "Kunlik bepul savollar har kuni soat 00:00 da (Toshkent vaqti) yangilanadi.\n\n"
                    "🎯 *Nima qilish mumkin?*\n"
                    "• Yuqoridagi berilgan taktik maslahatlarni 1v1 da mashq qiling.\n"
                    "• '⚡ REFLEKS SINOVI' trenajyorida reaktsiyangizni oshirib turing!"
                ),
                status="limit_reached",
                agent="deepseek_coach",
                daily_coach_queries_left=0,
                daily_coach_queries_max=5
            )

        # Increment query counter
        current_user.daily_coach_queries_count = (current_user.daily_coach_queries_count or 0) + 1
        await db.commit()

    ai_reply = await deepseek_referee_service.chat(
        telegram_id=user_tg_id,
        user_message=payload.message,
        language=payload.language or "uz",
        mode=req_mode,
        custom_history=history_payload
    )

    queries_left = None
    if req_mode == "coach":
        queries_left = 999 if is_unlimited else max(0, 5 - (current_user.daily_coach_queries_count or 0))

    return AIChatResponse(
        response=ai_reply,
        status="success",
        agent="deepseek_coach" if req_mode == "coach" else "deepseek_referee",
        daily_coach_queries_left=queries_left,
        daily_coach_queries_max=5
    )


@router.post("/verify-screenshot", response_model=VisionVerifyResponse)
async def verify_match_screenshot_json(
    payload: VisionVerifyRequest,
    current_user: User = Depends(get_current_user),
    _rate_limit: bool = Depends(check_rate_limit(max_requests=5, window_seconds=60))
):
    """
    Verify match result screenshot via JSON payload (with image_url or image_base64).
    Protected: Requires authenticated user and rate limited to 5 req/min.
    """
    if not payload.image_base64 and not payload.image_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="image_base64 yoki image_url taqdim etilishi shart."
        )

    result = await openai_vision_service.verify_match_screenshot(
        match_id=payload.match_id,
        image_base64=payload.image_base64,
        image_url=payload.image_url,
        expected_code=payload.expected_verifier_code
    )

    return result


@router.post("/verify-screenshot-upload", response_model=VisionVerifyResponse)
async def verify_match_screenshot_upload(
    match_id: int = Form(...),
    expected_code: Optional[str] = Form(None),
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    _rate_limit: bool = Depends(check_rate_limit(max_requests=5, window_seconds=60))
):
    """
    Verify match result screenshot via multipart file upload.
    Protected: Requires authenticated user and rate limited to 5 req/min.
    """
    content_type = (file.content_type or "image/jpeg").lower().strip()
    if not content_type.startswith("image/"):
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail="Faqat rasm fayllari qabul qilinadi."
        )

    max_image_bytes = 10 * 1024 * 1024  # 10 MB
    chunk_size = 64 * 1024
    chunks = []
    total_size = 0
    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        total_size += len(chunk)
        if total_size > max_image_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Yuklangan rasm hajmi 10 MB dan oshmasligi kerak."
            )
        chunks.append(chunk)

    file_bytes = b"".join(chunks)
    if not file_bytes:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Yuklangan fayl bo'sh."
        )

    encoded_b64 = f"data:{content_type};base64,{base64.b64encode(file_bytes).decode('utf-8')}"

    result = await openai_vision_service.verify_match_screenshot(
        match_id=match_id,
        image_base64=encoded_b64,
        image_url=None,
        expected_code=expected_code
    )

    return result


@router.post("/chat/clear-history")
async def clear_chat_history(
    telegram_id: int,
    current_user: User = Depends(get_current_user)
):
    """
    Clear memory / conversation context for a user.
    Protected: IDOR check ensures users can only clear their own history.
    """
    if current_user.telegram_id != telegram_id and getattr(current_user, "role", "user") != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Boshqa foydalanuvchi suhbat tarixini tozalash taqiqlangan"
        )

    deepseek_referee_service.clear_history(telegram_id)
    return {"status": "success", "message": f"User {telegram_id} suhbat tarixi tozalandi."}
