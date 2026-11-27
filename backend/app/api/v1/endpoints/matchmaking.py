import asyncio
import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import StreamingResponse

from app.schemas.matchmaking import (
    QueueJoinRequest,
    QueueLeaveRequest,
    QueueStatusResponse,
    MatchDetailResponse,
    RoomCodeUpdateRequest,
    ScreenshotSubmitRequest,
    ReportAFKRequest,
    ForfeitMatchRequest,
    MatchChatMessageRequest
)
from app.models.user import User
from app.core.security import get_current_user, get_current_user_optional, decode_access_token
from app.services.matchmaking_service import matchmaking_service
from app.services.sse_manager import sse_manager

logger = logging.getLogger(__name__)

router = APIRouter()


@router.post("/join", response_model=QueueStatusResponse)
async def join_queue(
    req: QueueJoinRequest,
    current_user: User = Depends(get_current_user)
):
    """
    Join the asynchronous matchmaking queue.
    Safely matches players based on Server, Device, and ELO rating.
    """
    user_tg_id = current_user.telegram_id
    success, message, match_id = await matchmaking_service.join_queue(
        telegram_id=user_tg_id,
        server=req.server or "Yevropa",
        device=req.device or "Telefon",
        weapon=req.weapon or "M416",
        host_preference=req.host_preference or "any"
    )
    if not success and not match_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)

    queue_status = "matched" if match_id else "searching"
    return QueueStatusResponse(
        in_queue=not bool(match_id),
        status=queue_status,
        match_id=match_id,
        message=message
    )


@router.post("/leave")
async def leave_queue(
    req: QueueLeaveRequest,
    current_user: User = Depends(get_current_user)
):
    """Remove player from the matchmaking queue."""
    user_tg_id = current_user.telegram_id
    success, message = await matchmaking_service.leave_queue(user_tg_id)
    if not success:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)
    return {"success": True, "message": message}


@router.get("/status")
async def get_status(
    telegram_id: Optional[int] = Query(None, description="User Telegram ID"),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """Get user's current status: idle, in queue, or inside active match."""
    target_tg_id = (current_user.telegram_id if current_user else None) or telegram_id
    if not target_tg_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Autentifikatsiya yoki telegram_id talab qilinadi."
        )
    return await matchmaking_service.get_queue_status(target_tg_id)


@router.get("/matches/{match_id}", response_model=MatchDetailResponse)
async def get_match_detail(
    match_id: int,
    telegram_id: Optional[int] = Query(None, description="User Telegram ID to determine participant role"),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """Get full details of a match, including remaining countdown time (15-min limit)."""
    target_tg_id = (current_user.telegram_id if current_user else None) or telegram_id or 0
    match_data = await matchmaking_service.get_match_detail(match_id, target_tg_id)
    if not match_data:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Match topilmadi.")
    return match_data


@router.post("/matches/{match_id}/room-code")
async def update_room_code(
    match_id: int,
    req: RoomCodeUpdateRequest,
    current_user: User = Depends(get_current_user)
):
    """Host player submits the PUBG Custom Room ID & Password for the Guest to join."""
    user_tg_id = current_user.telegram_id
    success, message = await matchmaking_service.update_room_code(
        match_id=match_id,
        telegram_id=user_tg_id,
        room_code=req.room_code
    )
    if not success:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)
    return {"success": True, "message": message}


@router.post("/matches/{match_id}/chat")
async def send_match_chat(
    match_id: int,
    req: MatchChatMessageRequest,
    current_user: User = Depends(get_current_user)
):
    """Send real-time tactical chat message to match opponent via SSE."""
    success, message, payload = await matchmaking_service.send_chat_message(
        match_id=match_id,
        user=current_user,
        text=req.text
    )
    if not success:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)
    return {"success": True, "message": message, "chat_message": payload}


@router.get("/matches/{match_id}/chat")
async def get_match_chat(
    match_id: int,
    current_user: User = Depends(get_current_user)
):
    """Fetch tactical chat message history for active match."""
    messages = await matchmaking_service.get_chat_history(
        match_id=match_id,
        telegram_id=current_user.telegram_id
    )
    return {"success": True, "messages": messages}


@router.post("/matches/{match_id}/submit-screenshot")
async def submit_match_screenshot(
    match_id: int,
    req: ScreenshotSubmitRequest,
    current_user: User = Depends(get_current_user)
):
    """
    Uploads match end screenshot for Anti-Cheat OCR & AI Vision inspection.
    Extracts kills, checks 4-digit code, and settles match result or flags dispute.
    """
    if not req.image_base64 and not req.image_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Skrinshot rasmi talab qilinadi (image_base64 yoki image_url)."
        )

    user_tg_id = current_user.telegram_id
    result = await matchmaking_service.process_screenshot_submission(
        match_id=match_id,
        telegram_id=user_tg_id,
        image_base64=req.image_base64,
        image_url=req.image_url,
        bypass_timer=bool(req.bypass_timer),
        expected_host_ign=req.expected_host_ign,
        expected_guest_ign=req.expected_guest_ign,
        async_mode=bool(req.async_mode)
    )
    return result


@router.post("/matches/{match_id}/report-afk")
async def report_opponent_afk(
    match_id: int,
    req: ReportAFKRequest,
    current_user: User = Depends(get_current_user)
):
    """Report opponent for not showing up in the room after 5 minutes."""
    user_tg_id = current_user.telegram_id
    success, message = await matchmaking_service.report_afk(
        match_id=match_id,
        reporter_tg_id=user_tg_id,
        reason=req.reason or "Raqib kelmadi"
    )
    if not success:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)
    return {"success": True, "message": message}


@router.post("/matches/{match_id}/forfeit")
async def forfeit_match(
    match_id: int,
    req: ForfeitMatchRequest,
    current_user: User = Depends(get_current_user)
):
    """
    Prematurely forfeit or cancel the match.
    Automatic defeat is recorded (-0.5 ball, or -1.0 ball if >= 4 infractions/week) and opponent is granted victory (+5.0 ball).
    """
    user_tg_id = current_user.telegram_id
    success, message, elo_penalty = await matchmaking_service.forfeit_match(
        match_id=match_id,
        telegram_id=user_tg_id
    )
    if not success:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=message)
    return {"success": True, "message": message, "elo_penalty": elo_penalty}


@router.get("/matches/history/{telegram_id}")
async def get_user_match_history(
    telegram_id: int,
    limit: int = 20,
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    """Returns recent completed matches for user in Ball format."""
    target_tg_id = (current_user.telegram_id if current_user else None) or telegram_id
    return await matchmaking_service.get_user_match_history(target_tg_id, limit=limit)


@router.get("/events/{telegram_id}")
async def sse_stream(
    telegram_id: int,
    token: Optional[str] = Query(None)
):
    """
    Server-Sent Events (SSE) real-time stream for TMA clients.
    Protected: Validates signed JWT token to prevent unauthorized eavesdropping.
    """
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="SSE stream ulanishi uchun avtorizatsiya tokeni talab qilinadi."
        )

    try:
        payload = decode_access_token(token)
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Yaroqsiz yoki muddati o'tgan token."
        )

    token_tg_id = payload.get("telegram_id")
    raw_sub = payload.get("sub")
    token_role = payload.get("role")

    is_owner = (token_tg_id is not None and int(token_tg_id) == telegram_id) or \
               (raw_sub is not None and str(raw_sub).isdigit() and int(raw_sub) == telegram_id)
    is_admin = token_role in ["admin", "super_admin"]

    if not is_owner and not is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Boshqa o'yinchining real-vaqt ma'lumotlar oqimiga ulanish taqiqlangan."
        )

    queue = await sse_manager.connect(telegram_id)

    async def event_generator():
        try:
            # Initial ping to keep connection alive
            yield f": connected for user {telegram_id}\n\n"
            while True:
                # Wait for next event or send keep-alive heartbeat every 20s
                try:
                    payload = await asyncio.wait_for(queue.get(), timeout=20.0)
                    yield payload
                except asyncio.TimeoutError:
                    yield ": heartbeat\n\n"
        except asyncio.CancelledError:
            pass
        finally:
            await sse_manager.disconnect(telegram_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no"
        }
    )
