import asyncio
import json
import logging
import re
from datetime import datetime
from typing import Optional, Tuple
import httpx
from sqlalchemy import select

from app.core.config import settings
from app.services.ai.prompts import VISION_ANTICHEAT_SYSTEM_PROMPT
from app.schemas.ai import VisionVerifyResponse, VisionPlayerResult
from app.db.session import AsyncSessionLocal
from app.models.ai_log import AILog
try:
    from app.models.match import Match
except ImportError:
    Match = None
from app.models.system_setting import SystemSetting
from app.models.user import User

logger = logging.getLogger(__name__)


def normalize_pubg_name(name: Optional[str]) -> str:
    """Normalizes PUBG nicknames for fuzzy comparison (ignoring clan prefixes, spaces, dots)."""
    if not name:
        return ""
    cleaned = name.lower()
    cleaned = re.sub(r'[\s\.\•\-\_\*\#\:\~\`]+', '', cleaned)
    if cleaned.startswith('fx'):
        cleaned = cleaned[2:]
    return cleaned


def match_nickname(scanned: Optional[str], registered: Optional[str]) -> bool:
    """Returns True if scanned nickname matches registered nickname with high tolerance."""
    if not scanned or not registered:
        return False
    n1 = normalize_pubg_name(scanned)
    n2 = normalize_pubg_name(registered)
    if not n1 or not n2:
        return False
    return (n1 in n2) or (n2 in n1) or (n1 == n2)


def parse_and_validate_timestamp(timestamp_raw: Optional[str], match_created_at: Optional[datetime]) -> Tuple[bool, Optional[str], str]:
    """
    Extracts UTC date & time from footer string and validates against match creation window.
    Supports both PUBG Mobile official UTC+0 footer timestamp and devices reporting Uzbekistan (UTC+5) local time.
    Example footer: '4.5.0.21412 - a5Cx/E - 3T*M4#rZy=W 2026-09-22 10:49(UTC+0)'
    """
    if not timestamp_raw:
        return False, None, "Skrinshotda pastki burchakdagi rasmiy UTC o'yin vaqti topilmadi."

    match = re.search(r'(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2})', timestamp_raw)
    if not match:
        return False, None, f"Skrinshotdagi o'yin vaqti formatini o'qib bo'lmadi ({timestamp_raw})."

    date_str, time_str = match.group(1), match.group(2)
    dt_str = f"{date_str} {time_str}"
    try:
        scanned_dt = datetime.strptime(dt_str, "%Y-%m-%d %H:%M")
    except Exception:
        return False, None, f"Noto'g'ri sana/vaqt formati: {dt_str}"

    if not match_created_at:
        return True, dt_str, f"Skrinshot vaqti: {dt_str} UTC"

    created_utc = match_created_at.replace(tzinfo=None) if match_created_at.tzinfo else match_created_at

    # Check both direct difference (both in UTC or both in local) and 5-hour offset (UTC+0 vs UTC+5)
    diff_direct = abs((scanned_dt - created_utc).total_seconds())
    diff_tz_plus5 = abs((scanned_dt - created_utc).total_seconds() - 5 * 3600)
    diff_tz_minus5 = abs((scanned_dt - created_utc).total_seconds() + 5 * 3600)

    effective_diff_sec = min(diff_direct, diff_tz_plus5, diff_tz_minus5)

    # Allowed time window: within 45 minutes of match start/completion
    if effective_diff_sec > 45 * 60:
        mins_diff = int(effective_diff_sec // 60)
        return False, dt_str, (
            f"SOXTA/ESKI SKRINSHOT! Skrinshot vaqti: {dt_str} (UTC), "
            f"Joriy match vaqti: {created_utc.strftime('%Y-%m-%d %H:%M')} UTC. "
            f"Vaqtlar farqi {mins_diff} daqiqa. Tizimni aldash qat'iyan taqiqlanadi!"
        )

    return True, dt_str, f"Skrinshot vaqti joriy matchga mos: {dt_str} UTC (Toshkent: +5 soat)"


class OpenAIVisionService:
    def __init__(self):
        self.api_key = settings.OPENAI_API_KEY
        self.base_url = settings.OPENAI_BASE_URL.rstrip("/")
        self.model = settings.OPENAI_VISION_MODEL  # e.g., "gpt-4o"
        self._semaphore: Optional[asyncio.Semaphore] = None

    @property
    def semaphore(self) -> asyncio.Semaphore:
        """
        Concurrency limiter: Ensures at most 5 simultaneous OpenAI Vision calls
        to protect against HTTP 429 Too Many Requests under heavy duel rush hours.
        """
        if self._semaphore is None:
            self._semaphore = asyncio.Semaphore(5)
        return self._semaphore

    async def verify_match_screenshot(
        self,
        match_id: int,
        image_base64: Optional[str] = None,
        image_url: Optional[str] = None,
        expected_code: Optional[str] = None,
        expected_host_name: Optional[str] = None,
        expected_guest_name: Optional[str] = None,
        match_created_at: Optional[datetime] = None
    ) -> VisionVerifyResponse:
        """
        Verify PUBG Mobile 1v1 match screenshot using OpenAI GPT-4o Vision.
        Extracts bottom footer UTC timestamp, matches player nicknames, resolves kills & winner,
        detects surrender/Hukmronlik or normal completion, and detects forged old screenshots.
        """
        if not self.api_key or self.api_key == "your_openai_api_key":
            logger.error("OPENAI_API_KEY is not configured.")
            return VisionVerifyResponse(
                match_id=match_id,
                decision="disputed",
                confidence_score=0.0,
                reason="OpenAI Vision API kaliti sozlanmagan. Hakamlar tekshiruvi kutilmoqda."
            )

        # 1. Fetch match and participants info from DB
        host_name = expected_host_name or "Host"
        guest_name = expected_guest_name or "Guest"
        host_id = None
        guest_id = None

        async with AsyncSessionLocal() as session:
            result = await session.execute(select(Match).where(Match.id == match_id))
            match = result.scalar_one_or_none()

            if match:
                host_id = match.host_id
                guest_id = match.guest_id
                if not match_created_at:
                    match_created_at = match.created_at

                if host_id and not expected_host_name:
                    res_h = await session.execute(select(User).where(User.id == host_id))
                    u_host = res_h.scalar_one_or_none()
                    if u_host:
                        host_name = u_host.in_game_name or f"User_{u_host.telegram_id}"

                if guest_id and not expected_guest_name:
                    res_g = await session.execute(select(User).where(User.id == guest_id))
                    u_guest = res_g.scalar_one_or_none()
                    if u_guest:
                        guest_name = u_guest.in_game_name or f"User_{u_guest.telegram_id}"

        # 2. Format image for OpenAI Vision
        if image_url:
            image_content = {"type": "image_url", "image_url": {"url": image_url, "detail": "high"}}
        elif image_base64:
            clean_b64 = image_base64
            if not clean_b64.startswith("data:image"):
                clean_b64 = f"data:image/jpeg;base64,{clean_b64}"
            image_content = {"type": "image_url", "image_url": {"url": clean_b64, "detail": "high"}}
        else:
            return VisionVerifyResponse(
                match_id=match_id,
                decision="rejected",
                confidence_score=0.0,
                reason="Skrinshot rasmi taqdim etilmadi (base64 yoki URL talab qilinadi)."
            )

        # 3. Construct prompt content with reference context
        created_str = match_created_at.strftime("%Y-%m-%d %H:%M UTC") if match_created_at else "CURRENT_TIME"
        user_prompt_text = (
            f"MATCH CONTEXT:\n"
            f"- Match ID: {match_id}\n"
            f"- Match Created Time (UTC): {created_str}\n"
            f"- Expected Participant 1 (Host): '{host_name}'\n"
            f"- Expected Participant 2 (Guest): '{guest_name}'\n\n"
            f"TASK FOR AI INSPECTOR:\n"
            f"1. Check if this is a genuine PUBG Mobile TDM (Warehouse) end-game result screen.\n"
            f"2. Read the official footer timestamp at the bottom-left corner (e.g. 'YYYY-MM-DD HH:MM(UTC+0)').\n"
            f"3. Determine match layout:\n"
            f"   - Template 1: Normal 1v1 completion (both players visible with kills and KD)\n"
            f"   - Template 2: 'Hukmronlik' / Domination (opponent surrendered or quit, right slot empty)\n"
            f"4. Read player nicknames, kills, and match outcome.\n"
            f"5. Check for Photoshop forgery, fake scores, or altered text.\n"
            f"6. Return strictly valid JSON matching the schema."
        )

        # Determine active system prompt for Vision Anti-Cheat
        active_system_prompt = VISION_ANTICHEAT_SYSTEM_PROMPT
        try:
            async with AsyncSessionLocal() as session:
                stmt = select(SystemSetting).where(SystemSetting.key == "ai_settings")
                res = await session.execute(stmt)
                st = res.scalar_one_or_none()
                if st and st.value_json:
                    ai_settings = json.loads(st.value_json)
                    if ai_settings.get("vision_enabled") is False:
                        return VisionVerifyResponse(
                            match_id=match_id,
                            decision="disputed",
                            confidence_score=0.0,
                            reason="Vision Anti-Cheat tizimi administrator tomonidan vaqtincha o'chirilgan."
                        )

                    mode = ai_settings.get("vision_prompt_mode", "text")
                    file_content = ai_settings.get("vision_file_content")
                    text_prompt = ai_settings.get("vision_prompt_text")

                    if mode == "file" and file_content and file_content.strip():
                        active_system_prompt = file_content.strip()
                    elif text_prompt and text_prompt.strip():
                        active_system_prompt = text_prompt.strip()
                    else:
                        active_system_prompt = VISION_ANTICHEAT_SYSTEM_PROMPT
        except Exception as err:
            logger.error(f"Failed to fetch ai_settings in vision service: {err}")

        messages = [
            {"role": "system", "content": active_system_prompt},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": user_prompt_text},
                    image_content
                ]
            }
        ]

        parsed_data = {}
        try:
            async with self.semaphore:
                async with httpx.AsyncClient(timeout=45.0) as client:
                    res = await client.post(
                        f"{self.base_url}/chat/completions",
                        headers={
                            "Authorization": f"Bearer {self.api_key}",
                            "Content-Type": "application/json"
                        },
                        json={
                            "model": self.model,
                            "messages": messages,
                            "response_format": {"type": "json_object"},
                            "temperature": 0.1,
                            "max_tokens": 850
                        }
                    )

                    if res.status_code != 200:
                        logger.error(f"OpenAI Vision error {res.status_code}: {res.text}")
                        return VisionVerifyResponse(
                            match_id=match_id,
                            decision="disputed",
                            confidence_score=0.0,
                            reason=f"OpenAI xizmatida xatolik yuz berdi: HTTP {res.status_code}"
                        )

                    result_json = res.json()
                    raw_content = result_json["choices"][0]["message"]["content"].strip()
                    parsed_data = json.loads(raw_content)

        except Exception as e:
            logger.exception(f"Exception during OpenAI Vision analysis: {e}")
            return VisionVerifyResponse(
                match_id=match_id,
                decision="disputed",
                confidence_score=0.0,
                reason=f"Skrinshotni tahlil qilishda texnik xatolik: {str(e)}"
            )

        # 4. Parse extracted values
        is_pubg = bool(parsed_data.get("is_pubg_screenshot", False))
        match_type = parsed_data.get("match_type", "full_match")
        timestamp_raw = parsed_data.get("timestamp_raw")
        timestamp_utc = parsed_data.get("timestamp_utc")

        left_dict = parsed_data.get("left_player") or {}
        right_dict = parsed_data.get("right_player") or {}

        left_player = VisionPlayerResult(
            name=left_dict.get("name"),
            kills=left_dict.get("kills"),
            kd=left_dict.get("kd"),
            is_winner=bool(left_dict.get("is_winner", False)),
            is_leaver=bool(left_dict.get("is_leaver", False))
        )
        right_player = VisionPlayerResult(
            name=right_dict.get("name"),
            kills=right_dict.get("kills"),
            kd=right_dict.get("kd"),
            is_winner=bool(right_dict.get("is_winner", False)),
            is_leaver=bool(right_dict.get("is_leaver", False))
        )

        tampering = bool(parsed_data.get("tampering_detected", False))
        confidence = float(parsed_data.get("confidence_score", 0.0))
        decision = parsed_data.get("decision", "disputed")
        reason = parsed_data.get("reason", "Natija tahlil qilindi.")

        # 5. Timestamp validation against match window
        is_time_valid, parsed_dt_str, time_msg = parse_and_validate_timestamp(timestamp_raw, match_created_at)
        if not timestamp_utc and parsed_dt_str:
            timestamp_utc = parsed_dt_str

        # 6. Map Left/Right players to Host/Guest based on nicknames
        host_player = VisionPlayerResult()
        guest_player = VisionPlayerResult()
        nickname_match_status = "matched"

        host_is_left = match_nickname(left_player.name, host_name)
        guest_is_right = match_nickname(right_player.name, guest_name)
        host_is_right = match_nickname(right_player.name, host_name)
        guest_is_left = match_nickname(left_player.name, guest_name)

        if host_is_left or guest_is_right:
            host_player = left_player
            guest_player = right_player
            nickname_match_status = "matched"
        elif host_is_right or guest_is_left:
            host_player = right_player
            guest_player = left_player
            nickname_match_status = "matched"
        else:
            any_host = match_nickname(left_player.name, host_name) or match_nickname(right_player.name, host_name)
            any_guest = match_nickname(left_player.name, guest_name) or match_nickname(right_player.name, guest_name)

            if any_host or any_guest:
                nickname_match_status = "partial"
            else:
                if host_name not in ["Host", "User"] and guest_name not in ["Guest", "User"]:
                    nickname_match_status = "mismatch"
                else:
                    nickname_match_status = "matched"

            if match_type == "surrender_domination":
                if match_nickname(left_player.name, host_name):
                    host_player = left_player
                    guest_player = VisionPlayerResult(name=guest_name, kills=right_player.kills or 0, is_leaver=True)
                elif match_nickname(left_player.name, guest_name):
                    guest_player = left_player
                    host_player = VisionPlayerResult(name=host_name, kills=right_player.kills or 0, is_leaver=True)
                else:
                    host_player = left_player
                    guest_player = right_player
            else:
                host_player = left_player
                guest_player = right_player

        # 7. Early Completion Check (if match submitted < 9.5 minutes from creation)
        early_completion_rejected = False
        early_completion_error = None
        if match_created_at:
            created_utc = match_created_at.replace(tzinfo=None) if match_created_at.tzinfo else match_created_at
            now_utc = datetime.utcnow()
            elapsed_minutes = (now_utc - created_utc).total_seconds() / 60.0
            if elapsed_minutes < 9.5:
                max_kills = max(left_player.kills or 0, right_player.kills or 0)
                is_surrender = (match_type == "surrender_domination") or (left_player.is_leaver or right_player.is_leaver) or (not right_player.name and left_player.name)
                is_40_kills = (max_kills >= 40)
                if not is_surrender and not is_40_kills:
                    early_completion_rejected = True
                    early_completion_error = (
                        "O'YIN TO'LIQ O'YNALMAGAN! Match boshlanganiga hali 10 daqiqa bo'lmadi. "
                        "40 kill urilmagan to'liq o'yin (10 daqiqalik jang tugashi) kamida 10 daqiqadan so'ng topshirilishi mumkin. "
                        "Agar raqibingiz o'yindan chiqib ketgan bo'lsa, 'Hukmronlik' (raqib tomoni bo'sh) skrinshotini yuklang!"
                    )

        # 8. Hierarchical Decision & Reason Assignment (NO OVERWRITING!)
        if not is_pubg:
            decision = "rejected"
            reason = "Yuklangan rasm PUBG Mobile Warehouse TDM o'yiniga tegishli emas! Iltimos, o'yin yakuniy natijasi skrinshotini yuklang."
        elif early_completion_rejected:
            decision = "rejected"
            reason = early_completion_error
        elif not is_time_valid and timestamp_raw:
            decision = "rejected"
            tampering = True
            reason = time_msg
        elif nickname_match_status == "mismatch":
            decision = "rejected"
            reason = f"O'YINCHI NIKNEYMLARI MOS KELMADI! Skrinshotda: '{left_player.name or 'Noma`lum'}' va '{right_player.name or 'Noma`lum'}'. Kutilgan duel ishtirokchilari: '{host_name}' va '{guest_name}'. Iltimos, o'z duelingiz natijasi skrinshotini yuklang!"
        elif tampering:
            decision = "rejected"
            reason = "Skrinshotda soxtalashtirish yoki tahrirlash belgilari aniqlandi."
        else:
            decision = "verified"
            reason = "Skrinshot barcha talablarga javob berdi va tasdiqlandi."

        # Determine winner: "host", "guest", "tie", "undetermined"
        winner = "undetermined"
        if host_player.is_winner or (host_player.kills is not None and guest_player.kills is not None and host_player.kills > guest_player.kills):
            winner = "host"
        elif guest_player.is_winner or (host_player.kills is not None and guest_player.kills is not None and guest_player.kills > host_player.kills):
            winner = "guest"
        elif host_player.kills is not None and guest_player.kills is not None and host_player.kills == guest_player.kills:
            winner = "tie"

        # 7. Update Match and AILog in DB
        match_status = None
        async with AsyncSessionLocal() as session:
            try:
                res_m = await session.execute(select(Match).where(Match.id == match_id))
                match_record = res_m.scalar_one_or_none()

                if match_record:
                    match_record.ai_verified = (decision == "verified")
                    match_record.ai_confidence = f"{confidence:.2f}"
                    if host_player.kills is not None:
                        match_record.host_score = host_player.kills
                    if guest_player.kills is not None:
                        match_record.guest_score = guest_player.kills

                    if decision == "disputed":
                        match_record.status = "disputed"
                    
                    match_status = match_record.status
                    await session.commit()
            except Exception as db_err:
                logger.error(f"Failed to update match {match_id} after AI verification: {db_err}")

            # Save AILog entry
            try:
                ai_log = AILog(
                    user_id=host_id,
                    match_id=match_id,
                    agent_type="openai_anti_cheat",
                    prompt_summary=f"Match {match_id} screenshot verify (timestamp={timestamp_utc}, type={match_type})",
                    response_summary=f"Decision={decision}, Winner={winner}, Confidence={confidence:.2f}, Reason={reason[:200]}",
                    status=decision
                )
                session.add(ai_log)
                await session.commit()
            except Exception as log_err:
                logger.error(f"Failed to record AILog for vision verification: {log_err}")

        return VisionVerifyResponse(
            is_pubg_screenshot=is_pubg,
            match_type=match_type,
            timestamp_raw=timestamp_raw,
            timestamp_utc=timestamp_utc,
            timestamp_valid=is_time_valid,
            early_completion_rejected=early_completion_rejected,
            nickname_match_status=nickname_match_status,
            left_player=left_player,
            right_player=right_player,
            host_player=host_player,
            guest_player=guest_player,
            winner=winner,
            tampering_detected=tampering,
            confidence_score=confidence,
            decision=decision,
            reason=reason,
            verifier_code_found=True,
            detected_verifier_code=None,
            code_matches=True,
            match_id=match_id,
            match_status=match_status
        )


openai_vision_service = OpenAIVisionService()
