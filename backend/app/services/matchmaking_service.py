import asyncio
import base64
import hashlib
import logging
import random
import time
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional, List, Tuple
from sqlalchemy import select, or_, and_, update, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.models.match import Match
from app.models.ai_log import AILog
from app.models.user_spin_inventory import UserSpinInventory
from app.services.sse_manager import sse_manager
from app.services.ai.openai_vision_service import openai_vision_service
from app.schemas.matchmaking import MatchDetailResponse, MatchParticipant

logger = logging.getLogger(__name__)


def extract_fps(device_str: Optional[str]) -> Optional[int]:
    """Extracts integer FPS (45, 60, 90, 120) from user device or selection string."""
    if not device_str:
        return None
    import re
    match = re.search(r'(\d+)', str(device_str))
    if match:
        val = int(match.group(1))
        if val in [45, 60, 90, 120]:
            return val
    return None


def compute_image_sha256(image_base64: Optional[str] = None, image_url: Optional[str] = None) -> Optional[str]:
    """
    Computes a cryptographic SHA-256 hash of the image content.
    Used for instant duplicate detection and anti-cheat fraud prevention.
    """
    if image_base64:
        clean_b64 = image_base64.strip()
        if clean_b64.startswith("data:image"):
            parts = clean_b64.split(",", 1)
            if len(parts) > 1:
                clean_b64 = parts[1]
        try:
            raw_bytes = base64.b64decode(clean_b64)
            return hashlib.sha256(raw_bytes).hexdigest()
        except Exception:
            return hashlib.sha256(clean_b64.encode("utf-8")).hexdigest()
    elif image_url:
        return hashlib.sha256(image_url.strip().encode("utf-8")).hexdigest()
    return None


def calculate_match_points(
    winner_elo: float,
    loser_elo: float,
    winner_kills: int,
    loser_kills: int,
    winner_fps: Optional[int] = None,
    loser_fps: Optional[int] = None
) -> float:
    """
    Calculates match points on a 1.0 to 10.0 scale based on:
    1. Rating parity on 10-ball scale (base 5.0 points; underdog can earn up to 6.0, favorite earns down to 4.0)
    2. Score margin multiplier based on 40-kill standard: M_score = 0.85 + 0.15 * (kill_diff / 40)
    3. FPS disparity bonus (lower FPS beating higher FPS)
    4. K/D personal skill bonus (KD >= 3.0 -> +0.8, KD >= 2.0 -> +0.4)
    5. Capped strictly at maximum 10.0 points (minimum 1.0 point).
    """
    # 1. Base Points on 10-ball scale (Divisor calibrated to 25.0 ball difference)
    ball_diff = (float(loser_elo) - float(winner_elo)) / 25.0
    ball_diff = max(-3.0, min(3.0, ball_diff))
    expected_winner = 1.0 / (1.0 + (10.0 ** ball_diff))
    base_points = 4.0 + 2.0 * (1.0 - expected_winner)

    # 2. Score Margin Multiplier based on 40 kills standard
    kill_diff = max(0, min(40, winner_kills - loser_kills))
    score_margin = 0.85 + 0.15 * (kill_diff / 40.0)

    # 3. FPS Disparity Bonus (Lower FPS beats Higher FPS)
    fps_bonus = 0.0
    if winner_fps and loser_fps:
        if winner_fps == 45 and loser_fps >= 120:
            fps_bonus = 1.5
        elif winner_fps == 45 and loser_fps >= 90:
            fps_bonus = 1.0
        elif winner_fps == 45 and loser_fps >= 60:
            fps_bonus = 0.5
        elif winner_fps == 60 and loser_fps >= 120:
            fps_bonus = 0.8
        elif winner_fps == 60 and loser_fps >= 90:
            fps_bonus = 0.4
        elif winner_fps == 90 and loser_fps >= 120:
            fps_bonus = 0.3

    # 4. K/D Skill Bonus
    deaths = max(1, loser_kills)
    match_kd = winner_kills / float(deaths)
    kd_bonus = 0.0
    if match_kd >= 3.0:
        kd_bonus = 0.8
    elif match_kd >= 2.0:
        kd_bonus = 0.4

    # 5. Total Match Points calculation capped at 10.0
    total = (base_points * score_margin) + fps_bonus + kd_bonus
    return round(min(10.0, max(1.0, total)), 1)


def calculate_weekly_penalty(user: User) -> Tuple[float, int, bool]:
    """
    Calculates dynamic penalty for heavy infractions:
    - Base heavy infraction penalty: -0.5 ball.
    - Weekly infraction counter resets every Monday 00:00 UTC.
    - 1st, 2nd, 3rd heavy infraction in the week: -0.5 ball.
    - 4th infraction and beyond in the week: escalated to -1.0 ball.
    Returns (penalty_amount, current_weekly_count, is_escalated)
    """
    now = datetime.utcnow()
    # Check if reset needed
    if not user.weekly_penalties_reset_at or now >= user.weekly_penalties_reset_at:
        user.weekly_penalties_count = 0
        # Calculate next Monday 00:00:00 UTC
        # weekday(): Monday is 0, Sunday is 6
        days_until_monday = (7 - now.weekday()) % 7
        if days_until_monday == 0:
            days_until_monday = 7
        next_monday = (now + timedelta(days=days_until_monday)).replace(hour=0, minute=0, second=0, microsecond=0)
        user.weekly_penalties_reset_at = next_monday

    user.weekly_penalties_count = (user.weekly_penalties_count or 0) + 1
    current_count = user.weekly_penalties_count
    if current_count >= 4:
        penalty = 1.0
        is_escalated = True
    else:
        penalty = 0.5
        is_escalated = False

    return penalty, current_count, is_escalated


def update_user_match_points(user: User, weapon: str, delta_points: float, is_win: bool, is_penalty: bool = False):
    """Updates overall and weapon-specific stats for user on 10-ball scale."""
    if delta_points > 0:
        user.elo_rating = round((user.elo_rating or 0.0) + delta_points, 1)
    elif delta_points < 0:
        user.elo_rating = max(0.0, round((user.elo_rating or 0.0) + delta_points, 1))

    user.matches_played = (user.matches_played or 0) + 1
    if is_win:
        user.wins = (user.wins or 0) + 1
    else:
        user.losses = (user.losses or 0) + 1

    clean_wpn = (weapon or "M416").strip().upper()
    if clean_wpn == "M24":
        if delta_points > 0:
            user.m24_elo = round((user.m24_elo or 0.0) + delta_points, 1)
        elif delta_points < 0:
            user.m24_elo = max(0.0, round((user.m24_elo or 0.0) + delta_points, 1))
        user.m24_matches = (user.m24_matches or 0) + 1
        if is_win:
            user.m24_wins = (user.m24_wins or 0) + 1
        else:
            user.m24_losses = (user.m24_losses or 0) + 1
    else: # M416
        if delta_points > 0:
            user.m416_elo = round((user.m416_elo or 0.0) + delta_points, 1)
        elif delta_points < 0:
            user.m416_elo = max(0.0, round((user.m416_elo or 0.0) + delta_points, 1))
        user.m416_matches = (user.m416_matches or 0) + 1
        if is_win:
            user.m416_wins = (user.m416_wins or 0) + 1
        else:
            user.m416_losses = (user.m416_losses or 0) + 1


async def apply_available_booster_if_any(
    session: AsyncSession,
    winner_user: User,
    match_id: int,
    base_points: float
) -> Tuple[float, Optional[float]]:
    """
    Checks if winner has an active X2 or X3 ELO booster in UserSpinInventory.
    If so, multiplies points, marks booster as used with match reference, and returns (boosted_points, multiplier).
    """
    if not winner_user or base_points <= 0:
        return base_points, None

    try:
        b_stmt = (
            select(UserSpinInventory)
            .where(
                UserSpinInventory.user_id == winner_user.id,
                UserSpinInventory.reward_type == "booster",
                UserSpinInventory.status == "available"
            )
            .order_by(UserSpinInventory.amount.desc(), UserSpinInventory.id.asc())
            .limit(1)
        )
        b_res = await session.execute(b_stmt)
        active_booster = b_res.scalar_one_or_none()
        if active_booster:
            multiplier = float(active_booster.amount) if active_booster.amount > 1.0 else 2.0
            boosted = round(base_points * multiplier, 1)
            active_booster.status = "used"
            active_booster.notes = f"Match #{match_id} g'alabasida ishlatildi ({int(multiplier)}X buker)"
            active_booster.updated_at = datetime.utcnow()
            logger.info(f"Booster applied for user #{winner_user.id}: {base_points} -> {boosted} pts ({multiplier}X)")
            return boosted, multiplier
    except Exception as e:
        logger.warning(f"Failed to check/apply booster for user #{winner_user.id}: {e}")

    return base_points, None


class QueuedPlayer:
    def __init__(self, user_id: int, telegram_id: int, in_game_name: str, pubg_id: str, server: str, device: str, elo_rating: float, weapon: str = "M416", host_preference: str = "any"):
        self.user_id = user_id
        self.telegram_id = telegram_id
        self.in_game_name = in_game_name
        self.pubg_id = pubg_id
        self.server = server
        self.device = device
        self.elo_rating = float(elo_rating)
        self.weapon = (weapon or "M416").strip().upper()
        self.host_preference = (host_preference or "any").strip().lower()
        self.joined_at = time.time()
        self.last_seen_at = time.time()

    @property
    def wait_seconds(self) -> int:
        return int(time.time() - self.joined_at)


class MatchmakingService:
    """Core Matchmaking Engine handling concurrent queues, matchmaking logic,
    15-minute timers, screenshot submission, and dispute arbitration."""

    def __init__(self):
        # Concurrency safety lock for in-memory queue operations
        self._lock = asyncio.Lock()
        # Active queue: user_id -> QueuedPlayer
        self._queue: Dict[int, QueuedPlayer] = {}
        # In-memory tactical chat history: match_id -> List[dict]
        self._match_chats: Dict[int, List[dict]] = {}
        # Sweeper background task handle
        self._sweeper_task: Optional[asyncio.Task] = None
        self._running = False

    # ---------------------------------------------------------
    # 1. QUEUE MANAGEMENT & MATCHING (CONCURRENCY SAFE)
    # ---------------------------------------------------------
    async def join_queue(self, telegram_id: int, server: str = "Yevropa", device: str = "Telefon", weapon: str = "M416", host_preference: str = "any") -> Tuple[bool, str, Optional[int]]:
        """
        Safely adds a player to the matchmaking queue.
        Returns: (success: bool, message: str, match_id: Optional[int])
        """
        async with AsyncSessionLocal() as session:
            # 1. Check user exists & registration
            res = await session.execute(select(User).where(User.telegram_id == telegram_id))
            user = res.scalar_one_or_none()
            
            if not user:
                return False, "Foydalanuvchi topilmadi. Avval botda /start bosing.", None
            
            if not user.pubg_id or not user.in_game_name:
                return False, "O'yinda ishtirok etish uchun avval profilingizni to'ldiring (PUBG ID va Nikneym).", None
                
            if user.is_banned:
                return False, "Hisobingiz qoidabuzarlik sababli cheklangan.", None

            # 2. Check if user already in an active match
            active_match = await self._get_user_active_match(session, user.id)
            if active_match:
                return False, f"Sizda allaqachon faol o'yin mavjud (Match #{active_match.id}).", active_match.id

        # 3. Add to in-memory queue under Lock to prevent race conditions
        async with self._lock:
            clean_pref = (host_preference or "any").strip().lower()
            if user.id in self._queue:
                self._queue[user.id].last_seen_at = time.time()
                self._queue[user.id].host_preference = clean_pref
                return True, "Siz allaqachon navbatdasiz. Raqib qidirilmoqda...", None

            clean_weapon = (weapon or "M416").strip().upper()
            if clean_weapon not in ("M416", "M24"):
                clean_weapon = "M416"

            player_rating = user.m24_elo if clean_weapon == "M24" else (user.m416_elo or user.elo_rating)

            player = QueuedPlayer(
                user_id=user.id,
                telegram_id=user.telegram_id,
                in_game_name=user.in_game_name,
                pubg_id=user.pubg_id,
                server=server or user.server or "Yevropa",
                device=device or user.device or "Telefon",
                elo_rating=player_rating or 0.0,
                weapon=clean_weapon,
                host_preference=clean_pref
            )
            self._queue[user.id] = player
            logger.info(f"Player {user.in_game_name} (ID: {user.id}, Weapon: {clean_weapon}, HostPref: {clean_pref}) joined queue. Current queue size: {len(self._queue)}")

            # Try to immediately match with existing queued players
            matched_pair = self._find_best_match_unlocked(player)

        # If a match was found, process it outside the primary lock
        if matched_pair:
            p1, p2 = matched_pair
            match = await self._create_match_in_db(p1, p2)
            if match:
                logger.info(f"Match #{match.id} successfully created between {p1.in_game_name} and {p2.in_game_name}")
                # Notify both via SSE and Telegram Bot
                await self._notify_match_found(match, p1, p2)
                return True, "Raqib topildi! O'yinga ulanmoqda...", match.id

        return True, "Navbatga qo'shildingiz. Mos raqib qidirilmoqda...", None

    async def leave_queue(self, telegram_id: int) -> Tuple[bool, str]:
        """Safely removes a player from the in-memory matchmaking queue."""
        async with self._lock:
            # Find user by telegram_id
            target_user_id = None
            for uid, player in self._queue.items():
                if player.telegram_id == telegram_id:
                    target_user_id = uid
                    break

            if target_user_id:
                del self._queue[target_user_id]
                logger.info(f"User {telegram_id} left the matchmaking queue.")
                return True, "Navbatdan muvaffaqiyatli chiqdingiz."
            return False, "Siz navbatda emassiz."

    async def get_queue_status(self, telegram_id: int) -> dict:
        """Returns the current queue or active match state for a user."""
        async with AsyncSessionLocal() as session:
            res = await session.execute(select(User).where(User.telegram_id == telegram_id))
            user = res.scalar_one_or_none()
            if not user:
                return {"in_queue": False, "status": "idle", "message": "Foydalanuvchi topilmadi."}

            active_match = await self._get_user_active_match(session, user.id)
            if active_match:
                return {
                    "in_queue": False,
                    "status": "matched",
                    "match_id": active_match.id,
                    "match_status": active_match.status,
                    "message": "Faol o'yiningiz mavjud."
                }

        async with self._lock:
            if user.id in self._queue:
                player = self._queue[user.id]
                player.last_seen_at = time.time()
                return {
                    "in_queue": True,
                    "status": "searching",
                    "queue_time_seconds": player.wait_seconds,
                    "server": player.server,
                    "device": player.device,
                    "message": "Mos raqib qidirilmoqda..."
                }

        return {"in_queue": False, "status": "idle", "message": "Navbatda emassiz."}

    def _find_best_match_unlocked(self, new_player: QueuedPlayer) -> Optional[Tuple[QueuedPlayer, QueuedPlayer]]:
        """
        Matching logic executed inside self._lock.
        Evaluates server, device, and expanding ELO range based on wait time.
        """
        best_candidate: Optional[QueuedPlayer] = None
        min_elo_diff = float("inf")

        for uid, candidate in self._queue.items():
            if candidate.user_id == new_player.user_id:
                continue

            # Fair matchmaking: Same weapon (M416 vs M416, M24 vs M24)
            cand_wpn = (getattr(candidate, 'weapon', 'M416') or 'M416').strip().upper()
            new_wpn = (getattr(new_player, 'weapon', 'M416') or 'M416').strip().upper()
            if cand_wpn != new_wpn:
                continue

            # Fair matchmaking: Same server, and matching FPS unless Barchasi (All) selected
            if candidate.server != new_player.server:
                continue

            cand_dev = (candidate.device or "").strip().lower()
            new_dev = (new_player.device or "").strip().lower()
            is_wildcard = cand_dev in ("barchasi", "all", "any") or new_dev in ("barchasi", "all", "any")
            if not is_wildcard and cand_dev != new_dev:
                continue

            # Expanding rating window on 10-ball scale: base 10.0 Ball, expanding by 5.0 Ball every 10 seconds of wait time
            max_wait = max(new_player.wait_seconds, candidate.wait_seconds)
            allowed_ball_diff = 10.0 + (max_wait // 10) * 5.0

            ball_diff = abs(candidate.elo_rating - new_player.elo_rating)
            if ball_diff <= allowed_ball_diff and ball_diff < min_elo_diff:
                min_elo_diff = ball_diff
                best_candidate = candidate

        if best_candidate:
            # Remove both from queue
            del self._queue[new_player.user_id]
            del self._queue[best_candidate.user_id]
            return (new_player, best_candidate)

        return None

    # ---------------------------------------------------------
    # 2. MATCH CREATION & DATABASE SYNC
    # ---------------------------------------------------------
    async def _create_match_in_db(self, p1: QueuedPlayer, p2: QueuedPlayer) -> Optional[Match]:
        """Creates the Match record in PostgreSQL with host preference or Coin-Flip, and 16-min timer."""
        # Determine host and guest based on preference or coin flip
        pref1 = getattr(p1, 'host_preference', 'any') or 'any'
        pref2 = getattr(p2, 'host_preference', 'any') or 'any'

        if pref1 == "yes" and pref2 != "yes":
            host_player, guest_player = p1, p2
        elif pref2 == "yes" and pref1 != "yes":
            host_player, guest_player = p2, p1
        elif pref1 == "no" and pref2 != "no":
            host_player, guest_player = p2, p1
        elif pref2 == "no" and pref1 != "no":
            host_player, guest_player = p1, p2
        else:
            # Coin flip: randomly assign Host and Guest
            players = [p1, p2]
            random.shuffle(players)
            host_player, guest_player = players[0], players[1]

        # Generate unique 4-digit Anti-Cheat verifier code (e.g., "7392")
        verifier_code = f"{random.randint(1000, 9999)}"
        # Set 16-minute game expiry limit (Warehouse TDM)
        expires_at = datetime.utcnow() + timedelta(minutes=16)

        async with AsyncSessionLocal() as session:
            match = Match(
                host_id=host_player.user_id,
                guest_id=guest_player.user_id,
                weapon=getattr(host_player, 'weapon', 'M416') or 'M416',
                status="lobby",
                verifier_code=verifier_code,
                expires_at=expires_at
            )
            session.add(match)
            await session.commit()
            await session.refresh(match)
            return match

    async def _get_user_active_match(self, session: AsyncSession, user_id: int) -> Optional[Match]:
        """Fetch ongoing active match for user if one exists."""
        stmt = select(Match).where(
            or_(Match.host_id == user_id, Match.guest_id == user_id),
            Match.status.in_(["lobby", "in_progress", "verifying"])
        ).order_by(Match.id.desc())
        res = await session.execute(stmt)
        return res.scalar_one_or_none()

    # ---------------------------------------------------------
    # 3. MATCH DETAILS & ROOM CODE UPDATES
    # ---------------------------------------------------------
    async def get_match_detail(self, match_id: int, telegram_id: int) -> Optional[MatchDetailResponse]:
        """Returns full match details, roles, and remaining countdown timer."""
        async with AsyncSessionLocal() as session:
            stmt = select(Match).where(Match.id == match_id)
            res = await session.execute(stmt)
            match = res.scalar_one_or_none()
            if not match:
                return None

            # Fetch host and guest users
            res_h = await session.execute(select(User).where(User.id == match.host_id))
            host_user = res_h.scalar_one_or_none()

            guest_user = None
            if match.guest_id:
                res_g = await session.execute(select(User).where(User.id == match.guest_id))
                guest_user = res_g.scalar_one_or_none()

            # Determine requesting user role
            your_role = "spectator"
            if host_user and host_user.telegram_id == telegram_id:
                your_role = "host"
            elif guest_user and guest_user.telegram_id == telegram_id:
                your_role = "guest"

            # Compute remaining seconds safely
            remaining_seconds = 0
            if match.expires_at:
                exp_naive = match.expires_at.replace(tzinfo=None) if match.expires_at.tzinfo else match.expires_at
                diff = (exp_naive - datetime.utcnow()).total_seconds()
                remaining_seconds = max(0, int(diff))

            return MatchDetailResponse(
                id=match.id,
                match_id=match.id,
                status=match.status,
                weapon=match.weapon or "M416",
                host=MatchParticipant.model_validate(host_user),
                guest=MatchParticipant.model_validate(guest_user) if guest_user else None,
                your_role=your_role,
                is_host=(your_role == "host"),
                room_code=match.room_code,
                verifier_code=match.verifier_code,
                expires_at=match.expires_at,
                remaining_seconds=remaining_seconds,
                host_score=match.host_score,
                guest_score=match.guest_score,
                winner_id=match.winner_id,
                is_afk_reported=match.is_afk_reported,
                dispute_reason=match.dispute_reason,
                created_at=match.created_at
            )

    async def update_room_code(self, match_id: int, telegram_id: int, room_code: str) -> Tuple[bool, str]:
        """Allows the Host to set Custom Room ID / Password and notifies the Guest."""
        async with AsyncSessionLocal() as session:
            stmt = select(Match).where(Match.id == match_id)
            res = await session.execute(stmt)
            match = res.scalar_one_or_none()
            if not match:
                return False, "Match topilmadi."

            res_h = await session.execute(select(User).where(User.id == match.host_id))
            host_user = res_h.scalar_one_or_none()

            if not host_user or host_user.telegram_id != telegram_id:
                return False, "Faqat Host o'yinchi Room kodini kirita oladi."

            match.room_code = room_code.strip()
            if match.status == "lobby":
                match.status = "in_progress"
            await session.commit()

            # Notify Guest
            if match.guest_id:
                res_g = await session.execute(select(User).where(User.id == match.guest_id))
                guest_user = res_g.scalar_one_or_none()
                if guest_user:
                    # SSE event
                    await sse_manager.send_event(guest_user.telegram_id, "room_code_updated", {
                        "match_id": match.id,
                        "room_code": room_code,
                        "verifier_code": match.verifier_code
                    })
                    # Telegram message
                    await self._send_telegram_notification(
                        guest_user.telegram_id,
                        f"🔑 **PUBG Xona Ma'lumotlari kiritildi!**\n\n"
                        f"🏠 **Room ID / Parol:** `{room_code}`\n\n"
                        f"Darhol xonaga kiring! O'yin yakunlangach, rasmiy natija jadvali va UTC vaqti ko'ringan skrinshotni topshiring."
                    )

            return True, "Xona kodi muvaffaqiyatli saqlandi va raqibga yuborildi."

    async def send_chat_message(self, match_id: int, user: User, text: str) -> Tuple[bool, str, Optional[dict]]:
        """
        Broadcasts a tactical chat message between participants of an active match via SSE.
        """
        clean_text = (text or "").strip()
        if not clean_text:
            return False, "Xabar matni bo'sh bo'lishi mumkin emas.", None

        if len(clean_text) > 300:
            clean_text = clean_text[:300]

        async with AsyncSessionLocal() as session:
            stmt = select(Match).where(Match.id == match_id)
            res = await session.execute(stmt)
            match = res.scalar_one_or_none()
            if not match:
                return False, "Match topilmadi.", None

            if match.status not in ["lobby", "in_progress", "verifying"]:
                return False, f"Ushbu match holatida ({match.status}) xabar yuborib bo'lmaydi.", None

            res_h = await session.execute(select(User).where(User.id == match.host_id))
            host_user = res_h.scalar_one_or_none()

            res_g = await session.execute(select(User).where(User.id == match.guest_id))
            guest_user = res_g.scalar_one_or_none()

            is_host = bool(host_user and host_user.id == user.id)
            is_guest = bool(guest_user and guest_user.id == user.id)

            if not is_host and not is_guest:
                return False, "Siz ushbu match ishtirokchisi emassiz.", None

            role = "host" if is_host else "guest"
            now_dt = datetime.utcnow()
            time_str = now_dt.strftime("%H:%M")
            payload = {
                "id": int(now_dt.timestamp() * 1000),
                "match_id": match.id,
                "sender_id": user.id,
                "sender_telegram_id": user.telegram_id,
                "name": user.in_game_name or f"User_{user.telegram_id}",
                "role": role,
                "text": clean_text,
                "time": time_str,
                "timestamp": int(now_dt.timestamp() * 1000)
            }

            # Save message in in-memory chat history (capped at 50 messages per match)
            if match.id not in self._match_chats:
                self._match_chats[match.id] = []
            self._match_chats[match.id].append(payload)
            if len(self._match_chats[match.id]) > 50:
                self._match_chats[match.id].pop(0)

            # Broadcast to both host and guest
            if host_user and guest_user:
                await sse_manager.broadcast_match_event(
                    host_user.telegram_id,
                    guest_user.telegram_id,
                    "chat_message",
                    payload
                )
            elif host_user:
                await sse_manager.send_event(host_user.telegram_id, "chat_message", payload)

            return True, "Xabar muvaffaqiyatli yuborildi.", payload

    async def get_chat_history(self, match_id: int, telegram_id: int) -> List[dict]:
        """Returns the in-memory chat message history for the match participants."""
        async with AsyncSessionLocal() as session:
            stmt = select(Match).where(Match.id == match_id)
            res = await session.execute(stmt)
            match = res.scalar_one_or_none()
            if not match:
                return []

            # Verify that user is participant
            res_u = await session.execute(select(User).where(User.telegram_id == telegram_id))
            user = res_u.scalar_one_or_none()
            if not user or (user.id != match.host_id and user.id != match.guest_id):
                return []

        return list(self._match_chats.get(match_id, []))


    # ---------------------------------------------------------
    # 4. SCREENSHOT SUBMISSION & AI VERIFICATION
    # ---------------------------------------------------------
    async def process_screenshot_submission(
        self,
        match_id: int,
        telegram_id: int,
        image_base64: Optional[str] = None,
        image_url: Optional[str] = None,
        bypass_timer: bool = False,
        expected_host_ign: Optional[str] = None,
        expected_guest_ign: Optional[str] = None,
        async_mode: bool = False
    ) -> dict:
        """
        Processes a match screenshot submitted by a player.
        Supports:
        1. Instant Cryptographic SHA-256 duplicate detection & fraud rejection.
        2. Concurrency limiting via OpenAI vision semaphore.
        3. Asynchronous background settlement or immediate verification.
        4. Multi-stage AI Vision verification (PUBG check, timestamp validity, nickname match).
        """
        async with AsyncSessionLocal() as session:
            stmt = select(Match).where(Match.id == match_id)
            res = await session.execute(stmt)
            match = res.scalar_one_or_none()

            # Check if found match is expired/completed/cancelled or too old (e.g. older than 2 hours)
            now_utc = datetime.utcnow()
            if match:
                is_stale_status = match.status in ["completed", "cancelled", "expired"]
                is_stale_time = match.created_at and (now_utc - match.created_at.replace(tzinfo=None)).total_seconds() > 7200
                if is_stale_status or is_stale_time:
                    match = None

            # 1. Fallback match resolution for local dev & active duel sessions
            if not match and telegram_id:
                u_res = await session.execute(select(User).where(User.telegram_id == telegram_id))
                cur_u = u_res.scalar_one_or_none()
                if cur_u:
                    # Look up currently active match (lobby, in_progress, verifying)
                    stmt_u = select(Match).where(
                        and_(
                            or_(Match.host_id == cur_u.id, Match.guest_id == cur_u.id),
                            Match.status.in_(["lobby", "in_progress", "verifying"])
                        )
                    ).order_by(Match.id.desc()).limit(1)
                    m_res = await session.execute(stmt_u)
                    match = m_res.scalar_one_or_none()

            if not match:
                return {
                    "status": "error",
                    "code": "match_not_found",
                    "message": "Aktiv match topilmadi yoki o'yin muddati tugagan."
                }

            # Identify submitting player
            res_h = await session.execute(select(User).where(User.id == match.host_id))
            host_user = res_h.scalar_one_or_none()

            res_g = await session.execute(select(User).where(User.id == match.guest_id))
            guest_user = res_g.scalar_one_or_none()

            is_host = bool(host_user and host_user.telegram_id == telegram_id)
            is_guest = bool(guest_user and guest_user.telegram_id == telegram_id)

            if not is_host and not is_guest:
                return {
                    "status": "error",
                    "code": "unauthorized_participant",
                    "message": "Siz ushbu match ishtirokchisi emassiz."
                }

            # 2. Cryptographic SHA-256 Duplicate Screenshot Fraud Check
            image_hash = compute_image_sha256(image_base64=image_base64, image_url=image_url)
            if image_hash:
                dup_stmt = select(Match).where(
                    Match.screenshot_hash == image_hash,
                    Match.id != match.id,
                    Match.status.in_(["completed", "verifying", "disputed"])
                ).limit(1)
                dup_res = await session.execute(dup_stmt)
                duplicate_match = dup_res.scalar_one_or_none()

                if duplicate_match:
                    logger.warning(
                        f"DUPLICATE SCREENSHOT FRAUD: Match #{match.id} by user {telegram_id} reused screenshot "
                        f"from Match #{duplicate_match.id} (hash: {image_hash[:12]}...)"
                    )
                    submitter_user = host_user if is_host else guest_user
                    innocent_user = guest_user if is_host else host_user

                    match.status = "completed"
                    match.screenshot_hash = image_hash
                    match.dispute_reason = f"Takroriy skrinshot fraud: Match #{duplicate_match.id} bilan bir xil rasm"
                    match.winner_id = innocent_user.id if innocent_user else None

                    penalty = 0.5
                    weekly_count = 1
                    is_escalated = False
                    m_wpn = getattr(match, 'weapon', 'M416') or 'M416'

                    if submitter_user:
                        penalty, weekly_count, is_escalated = calculate_weekly_penalty(submitter_user)
                        update_user_match_points(submitter_user, m_wpn, -penalty, is_win=False, is_penalty=True)

                    if innocent_user:
                        update_user_match_points(innocent_user, m_wpn, 5.0, is_win=True)

                    await session.commit()

                    # Telegram & SSE notifications
                    if submitter_user:
                        escalation_warning = "\n⚠️ **Diqqat:** Haftalik 4-jarimadan so'ng jarima -1.0 ballga oshirildi!" if is_escalated else f"\n📌 Haftalik og'ir jarimalar holati: {weekly_count}/4"
                        await self._send_telegram_notification(
                            submitter_user.telegram_id,
                            f"🚫 **TAKRORIY / SOXTA SKRINSHOT ANIQLANDI!** (Match #{match.id})\n\n"
                            f"⚠️ Ushbu skrinshot avval boshqa matchda (#{duplicate_match.id}) ishlatilgan.\n"
                            f"📉 Tizimni aldashga uringaningiz uchun texnik mag'lubiyat va **-{penalty} ball jarima** belgilandi! (Joriy Ball: {submitter_user.elo_rating}){escalation_warning}"
                        )
                    if innocent_user:
                        await self._send_telegram_notification(
                            innocent_user.telegram_id,
                            f"🏆 **TEXNIK G'ALABA!** (Match #{match.id})\n\n"
                            f"Raqibingiz boshqa o'yin skrinshotini yuklashga urindi va diskvalifikatsiya qilindi.\n"
                            f"⭐️ Sizga texnik g'alaba yozildi: **+5.0 ball** (Joriy Ball: {innocent_user.elo_rating})"
                        )

                    event_data = {
                        "match_id": match.id,
                        "status": "completed",
                        "winner_id": innocent_user.id if innocent_user else None,
                        "winner_name": innocent_user.in_game_name if innocent_user else "Opponent",
                        "host_score": 0,
                        "guest_score": 0,
                        "earned_points": 5.0
                    }
                    opp_tg = innocent_user.telegram_id if innocent_user else telegram_id
                    await sse_manager.broadcast_match_event(telegram_id, opp_tg, "match_completed", event_data)

                    return {
                        "success": False,
                        "stage": 2,
                        "error_type": "forged_timestamp_penalty",
                        "decision": "rejected",
                        "penalty_applied": True,
                        "penalty_ball": penalty,
                        "weekly_penalties_count": weekly_count,
                        "is_escalated": is_escalated,
                        "message": "TAKRORIY SKRINSHOT ANIQLANDI!",
                        "reason": f"TAKRORIY SKRINSHOT: Ushbu skrinshot avval boshqa matchda (#{duplicate_match.id}) ishlatilgan bo'lib, qayta yuklash qat'iyan taqiqlanadi! Texnik mag'lubiyat va -{penalty} ball jarima belgilandi! (Haftalik limit: {weekly_count}/4)"
                    }

                # Check if this exact match is currently verifying with the same screenshot
                if match.screenshot_hash == image_hash and match.status == "verifying":
                    return {
                        "success": True,
                        "status": "processing",
                        "decision": "processing",
                        "message": "Ushbu skrinshot hozirda AI tekshiruvida, iltimos kuting...",
                        "match_id": match.id
                    }

                match.screenshot_hash = image_hash

            saved_screenshot = image_url or "uploaded_base64_screenshot"
            if is_host:
                match.host_screenshot_url = saved_screenshot
            else:
                match.guest_screenshot_url = saved_screenshot
            match.status = "verifying"
            await session.commit()

            host_ign = expected_host_ign or (host_user.in_game_name if host_user and host_user.in_game_name else f"Host_{match.host_id}")
            guest_ign = expected_guest_ign or (guest_user.in_game_name if guest_user and guest_user.in_game_name else f"Guest_{match.guest_id}")

            if async_mode:
                # Offload AI Vision & settlement to detached non-blocking background task
                asyncio.create_task(
                    self._execute_vision_and_settle(
                        match_id=match.id,
                        telegram_id=telegram_id,
                        image_base64=image_base64,
                        image_url=image_url,
                        bypass_timer=bypass_timer,
                        expected_host_ign=host_ign,
                        expected_guest_ign=guest_ign,
                        is_background=True
                    )
                )
                return {
                    "success": True,
                    "status": "processing",
                    "decision": "processing",
                    "message": "Skrinshot qabul qilindi. AI Vision tahlili fonda amalga oshirilmoqda...",
                    "match_id": match.id
                }

            # Inline synchronous execution with concurrency limiter
            return await self._execute_vision_and_settle(
                match_id=match.id,
                telegram_id=telegram_id,
                image_base64=image_base64,
                image_url=image_url,
                bypass_timer=bypass_timer,
                expected_host_ign=host_ign,
                expected_guest_ign=guest_ign,
                is_background=False
            )

    async def _execute_vision_and_settle(
        self,
        match_id: int,
        telegram_id: int,
        image_base64: Optional[str] = None,
        image_url: Optional[str] = None,
        bypass_timer: bool = False,
        expected_host_ign: Optional[str] = None,
        expected_guest_ign: Optional[str] = None,
        is_background: bool = False
    ) -> dict:
        """
        Executes GPT-4o Vision Anti-Cheat analysis, score resolution, points calculation,
        and database settlement. Can run both inline or as a detached background task.
        """
        try:
            async with AsyncSessionLocal() as session:
                stmt = select(Match).where(Match.id == match_id)
                res = await session.execute(stmt)
                match = res.scalar_one_or_none()

                if not match:
                    logger.error(f"_execute_vision_and_settle: Match #{match_id} not found")
                    return {"success": False, "error_type": "match_not_found", "message": "Match topilmadi."}

                res_h = await session.execute(select(User).where(User.id == match.host_id))
                host_user = res_h.scalar_one_or_none()

                res_g = await session.execute(select(User).where(User.id == match.guest_id))
                guest_user = res_g.scalar_one_or_none()

                is_host = bool(host_user and host_user.telegram_id == telegram_id)
                is_guest = bool(guest_user and guest_user.telegram_id == telegram_id)

                host_ign = expected_host_ign or (host_user.in_game_name if host_user and host_user.in_game_name else f"Host_{match.host_id}")
                guest_ign = expected_guest_ign or (guest_user.in_game_name if guest_user and guest_user.in_game_name else f"Guest_{match.guest_id}")

                vision_result = await openai_vision_service.verify_match_screenshot(
                    match_id=match.id,
                    image_base64=image_base64,
                    image_url=image_url,
                    expected_host_name=host_ign,
                    expected_guest_name=guest_ign,
                    match_created_at=match.created_at
                )

                # Stage 1: Check if image is actually PUBG Mobile TDM
                if not vision_result.is_pubg_screenshot:
                    reason = "Yuklangan rasm PUBG Mobile o'yiniga tegishli emas! Iltimos, faqat PUBG Mobile Warehouse TDM o'yin yakuniy statistika skrinshotini yuklang."
                    if is_background:
                        await sse_manager.send_event(telegram_id, "match_disputed", {"match_id": match.id, "error_type": "not_pubg", "message": reason})
                        await self._send_telegram_notification(telegram_id, f"⚠️ **SKRINSHOT QABUL QILINMADI** (Match #{match.id})\n\n{reason}")
                    return {
                        "success": False,
                        "stage": 1,
                        "error_type": "not_pubg",
                        "decision": "rejected",
                        "message": "Yuklangan rasm PUBG Mobile o'yiniga tegishli emas!",
                        "reason": reason
                    }

                # Stage 2: Check for invalid early submission (< 10 mins with regular unfinished score)
                if vision_result.early_completion_rejected:
                    if is_background:
                        await sse_manager.send_event(telegram_id, "match_disputed", {"match_id": match.id, "error_type": "early_completion_rejected", "message": vision_result.reason})
                        await self._send_telegram_notification(telegram_id, f"⚠️ **O'YIN TO'LIQ O'YNALMAGAN** (Match #{match.id})\n\n{vision_result.reason}")
                    return {
                        "success": False,
                        "stage": 2,
                        "error_type": "early_completion_rejected",
                        "decision": "rejected",
                        "message": vision_result.reason,
                        "reason": vision_result.reason
                    }

                # Stage 2: Tampering & Fake Timestamp Fraud Check
                if vision_result.tampering_detected or not vision_result.timestamp_valid:
                    submitter_user = host_user if is_host else guest_user
                    innocent_user = guest_user if is_host else host_user

                    match.status = "completed"
                    match.dispute_reason = f"Soxtalashtirish: {vision_result.reason}"
                    match.winner_id = innocent_user.id if innocent_user else None

                    penalty = 0.5
                    weekly_count = 1
                    is_escalated = False
                    m_wpn = getattr(match, 'weapon', 'M416') or 'M416'

                    if submitter_user:
                        penalty, weekly_count, is_escalated = calculate_weekly_penalty(submitter_user)
                        update_user_match_points(submitter_user, m_wpn, -penalty, is_win=False, is_penalty=True)

                    if innocent_user:
                        update_user_match_points(innocent_user, m_wpn, 5.0, is_win=True)

                    await session.commit()

                    if submitter_user:
                        escalation_warning = "\n⚠️ **Diqqat:** Haftalik 4-jarimadan so'ng jarima -1.0 ballga oshirildi!" if is_escalated else f"\n📌 Haftalik og'ir jarimalar holati: {weekly_count}/4"
                        await self._send_telegram_notification(
                            submitter_user.telegram_id,
                            f"🚫 **SOXTA SKRINSHOT ANIQLANDI!** (Match #{match.id})\n\n"
                            f"⚠️ {vision_result.reason}\n"
                            f"📉 Sizga soxtalik uchun texnik mag'lubiyat va **-{penalty} ball jarima** qo'llandi! (Joriy Ball: {submitter_user.elo_rating}){escalation_warning}"
                        )
                    if innocent_user:
                        await self._send_telegram_notification(
                            innocent_user.telegram_id,
                            f"🏆 **TEXNIK G'ALABA!** (Match #{match.id})\n\n"
                            f"Raqibingiz soxta/eski skrinshot yuklashga urindi va diskvalifikatsiya qilindi.\n"
                            f"⭐️ Sizga texnik g'alaba yozildi: **+5.0 ball** (Joriy Ball: {innocent_user.elo_rating})"
                        )

                    event_data = {
                        "match_id": match.id,
                        "status": "completed",
                        "winner_id": innocent_user.id if innocent_user else None,
                        "winner_name": innocent_user.in_game_name if innocent_user else "Opponent",
                        "host_score": 0,
                        "guest_score": 0,
                        "earned_points": 5.0
                    }
                    opp_tg = innocent_user.telegram_id if innocent_user else telegram_id
                    await sse_manager.broadcast_match_event(telegram_id, opp_tg, "match_completed", event_data)

                    return {
                        "success": False,
                        "stage": 2,
                        "error_type": "forged_timestamp_penalty",
                        "decision": "rejected",
                        "penalty_applied": True,
                        "penalty_ball": penalty,
                        "weekly_penalties_count": weekly_count,
                        "is_escalated": is_escalated,
                        "message": f"SOXTA SKRINSHOT: {vision_result.reason}",
                        "reason": f"SOXTA SKRINSHOT / ESKI VAQT: {vision_result.reason} Ushbu skrinshot eski yoki boshqa duelga tegishli bo'lgani sababli texnik mag'lubiyat va -{penalty} ball jarima belgilandi! (Haftalik limit: {weekly_count}/4)"
                    }

                # Stage 2: Player Nickname Verification
                if vision_result.nickname_match_status == "mismatch":
                    reason = vision_result.reason or f"Skrinshotdagi o'yinchi niklari ({vision_result.left_player.name or 'Noma`lum'} va {vision_result.right_player.name or 'Noma`lum'}) ushbu duel ishtirokchilariga ({host_ign} va {guest_ign}) mos kelmadi. Boshqalarning o'yin natijasini yuklash taqiqlanadi!"
                    if is_background:
                        await sse_manager.send_event(telegram_id, "match_disputed", {"match_id": match.id, "error_type": "nickname_mismatch", "message": reason})
                        await self._send_telegram_notification(telegram_id, f"⚠️ **NIKLAR MOS KELMADI** (Match #{match.id})\n\n{reason}")
                    return {
                        "success": False,
                        "stage": 2,
                        "error_type": "nickname_mismatch",
                        "decision": "rejected",
                        "message": vision_result.reason or "Skrinshotdagi niklar mos kelmadi.",
                        "reason": reason
                    }

                if vision_result.decision == "rejected":
                    reason = f"Skrinshot tahlildan o'tmadi: {vision_result.reason}. Iltimos, haqiqiy o'yin yakuni natijasini yuklang."
                    if is_background:
                        await sse_manager.send_event(telegram_id, "match_disputed", {"match_id": match.id, "error_type": "rejected", "message": reason})
                    return {
                        "success": False,
                        "stage": 2,
                        "error_type": "rejected",
                        "decision": "rejected",
                        "message": vision_result.reason,
                        "reason": reason
                    }

                # Resolve Winner and Scores
                host_kills = vision_result.host_player.kills or 0
                guest_kills = vision_result.guest_player.kills or 0
                match.host_score = host_kills
                match.guest_score = guest_kills

                winner_user = None
                loser_user = None
                if vision_result.winner == "host" or host_kills > guest_kills:
                    winner_user = host_user
                    loser_user = guest_user
                elif vision_result.winner == "guest" or guest_kills > host_kills:
                    winner_user = guest_user
                    loser_user = host_user

                both_submitted = bool(match.host_screenshot_url and match.guest_screenshot_url)

                if both_submitted or vision_result.confidence_score >= 0.85:
                    if winner_user:
                        match.winner_id = winner_user.id
                        match.status = "completed"
                        match.ai_verified = True
                        match.ai_confidence = str(vision_result.confidence_score)

                        w_kills = host_kills if winner_user.id == host_user.id else guest_kills
                        l_kills = guest_kills if winner_user.id == host_user.id else host_kills
                        w_fps = extract_fps(winner_user.device)
                        l_fps = extract_fps(loser_user.device) if loser_user else None

                        earned_points = calculate_match_points(
                            winner_elo=winner_user.elo_rating,
                            loser_elo=loser_user.elo_rating if loser_user else winner_user.elo_rating,
                            winner_kills=w_kills,
                            loser_kills=l_kills,
                            winner_fps=w_fps,
                            loser_fps=l_fps
                        )

                        earned_points, booster_mult = await apply_available_booster_if_any(session, winner_user, match.id, earned_points)

                        m_wpn = getattr(match, 'weapon', 'M416') or 'M416'
                        update_user_match_points(winner_user, m_wpn, earned_points, is_win=True)
                        # Synergistic Reward: Winning 1v1 Arena awards +50 FX Coins to the winner's wallet
                        winner_user.coins = (winner_user.coins or 0) + 50

                        if loser_user:
                            update_user_match_points(loser_user, m_wpn, 0.0, is_win=False)

                        await session.commit()
                        await self._notify_match_completion(match, winner_user, loser_user, host_kills, guest_kills, earned_points)

                        return {
                            "success": True,
                            "decision": "verified",
                            "winner": winner_user.in_game_name,
                            "score": f"{host_kills} - {guest_kills}",
                            "kills": host_kills if is_host else guest_kills,
                            "match_type": vision_result.match_type,
                            "timestamp_utc": vision_result.timestamp_utc,
                            "earned_points": earned_points,
                            "message": f"Natija tasdiqlandi va o'yin yakunlandi! (+{earned_points} ball)"
                        }
                else:
                    match.status = "verifying"
                    match.winner_id = winner_user.id if winner_user else None
                    await session.commit()

                    opponent = guest_user if is_host else host_user
                    submitter = host_user if is_host else guest_user
                    if opponent:
                        await self._send_telegram_notification(
                            opponent.telegram_id,
                            f"📸 **Raqibingiz ({submitter.in_game_name}) o'yin natijasi skrinshotini yukladi!**\n\n"
                            f"📊 Da'vo qilingan hisob: {host_kills} — {guest_kills}\n"
                            f"⏳ Agar natijaga e'tirozingiz bo'lsa, 15 minutlik taymer tugashigacha o'z skrinshotingizni yuklang!"
                        )

                    return {
                        "success": True,
                        "decision": "pending_confirmation",
                        "score": f"{host_kills} - {guest_kills}",
                        "kills": host_kills if is_host else guest_kills,
                        "match_type": vision_result.match_type,
                        "timestamp_utc": vision_result.timestamp_utc,
                        "message": "Skrinshot qabul qilindi. Raqib tasdig'i yoki vaqt tugashi kutilmoqda."
                    }
        except Exception as e:
            logger.error(f"Error in _execute_vision_and_settle for match #{match_id}: {e}", exc_info=True)
            if is_background:
                await sse_manager.send_event(telegram_id, "match_disputed", {"match_id": match_id, "error_type": "exception", "message": str(e)})
            return {"success": False, "error_type": "server_error", "message": f"Server xatoligi: {e}"}

    # ---------------------------------------------------------
    # 5. AFK REPORTING (NO-SHOW)
    # ---------------------------------------------------------
    async def report_afk(self, match_id: int, reporter_tg_id: int, reason: str = "Raqib xonaga kirmadi") -> Tuple[bool, str]:
        """Allows a player to report an inactive/absent opponent."""
        async with AsyncSessionLocal() as session:
            stmt = select(Match).where(Match.id == match_id)
            res = await session.execute(stmt)
            match = res.scalar_one_or_none()
            if not match:
                return False, "Match topilmadi."

            if match.status not in ["lobby", "in_progress"]:
                return False, f"Ushbu holatda ({match.status}) shikoyat qilib bo'lmaydi."

            res_h = await session.execute(select(User).where(User.id == match.host_id))
            host_user = res_h.scalar_one_or_none()
            res_g = await session.execute(select(User).where(User.id == match.guest_id))
            guest_user = res_g.scalar_one_or_none()

            reporter = host_user if host_user and host_user.telegram_id == reporter_tg_id else guest_user
            reported_user = guest_user if reporter == host_user else host_user

            if not reporter or not reported_user:
                return False, "O'yin ishtirokchisi aniqlanmadi."

            match.is_afk_reported = True
            match.afk_reported_by_id = reporter.id
            match.dispute_reason = f"AFK Report: {reason}"
            await session.commit()

            # SSE broadcast to alert both participants
            event_data = {
                "match_id": match.id,
                "reported_by_id": reporter.id,
                "reported_by_name": reporter.in_game_name or "Raqib",
                "reason": reason
            }
            if host_user and guest_user:
                await sse_manager.broadcast_match_event(host_user.telegram_id, guest_user.telegram_id, "afk_reported", event_data)

            # Shorter countdown or alert to reported user
            await self._send_telegram_notification(
                reported_user.telegram_id,
                f"⚠️ **DIQQAT: Raqibingiz sizni o'yinga kirmaganlikda xabar qildi!**\n\n"
                f"Sizga 2 daqiqa vaqt beriladi. Agar zudlik bilan o'yinga kirmasangiz yoki natija yuklamasangiz, "
                f"texnik mag'lubiyat yoziladi!"
            )
            return True, "Shikoyat qabul qilindi. Raqibga shoshilinch ogohlantirish yuborildi."

    async def forfeit_match(self, match_id: int, telegram_id: int) -> Tuple[bool, str, float]:
        """
        Player forfeits or cancels the match prematurely.
        The cancelling user automatically receives a defeat and -0.5 ball (or -1.0 ball if >= 4 penalties in week).
        The opponent receives a technical victory and +5.0 ball.
        """
        async with AsyncSessionLocal() as session:
            stmt = select(Match).where(Match.id == match_id)
            res = await session.execute(stmt)
            match = res.scalar_one_or_none()
            if not match:
                return False, "Match topilmadi.", 0.0

            if match.status in ["completed", "cancelled"]:
                return False, f"Ushbu o'yin allaqachon yakunlangan ({match.status}).", 0.0

            res_h = await session.execute(select(User).where(User.id == match.host_id))
            host_user = res_h.scalar_one_or_none()
            res_g = await session.execute(select(User).where(User.id == match.guest_id))
            guest_user = res_g.scalar_one_or_none()

            is_host = host_user and host_user.telegram_id == telegram_id
            is_guest = guest_user and guest_user.telegram_id == telegram_id

            if not is_host and not is_guest:
                return False, "Siz ushbu o'yin ishtirokchisi emassiz.", 0.0

            # The cancelling user is the loser, the opponent is the winner
            if is_host:
                loser_user = host_user
                winner_user = guest_user
            else:
                loser_user = guest_user
                winner_user = host_user

            match.status = "completed"
            match.dispute_reason = "Texnik mag'lubiyat: O'yinchi matchni muddatidan oldin bekor qildi"
            
            penalty = 0.5
            weekly_count = 1
            is_escalated = False

            m_wpn = getattr(match, 'weapon', 'M416') or 'M416'
            if loser_user:
                penalty, weekly_count, is_escalated = calculate_weekly_penalty(loser_user)
                update_user_match_points(loser_user, m_wpn, -penalty, is_win=False, is_penalty=True)

            win_points = 5.0
            if winner_user:
                match.winner_id = winner_user.id
                win_points, _ = await apply_available_booster_if_any(session, winner_user, match.id, win_points)
                update_user_match_points(winner_user, m_wpn, win_points, is_win=True)

            await session.commit()

            escalation_warning = "\n⚠️ **Diqqat:** Haftalik 4-jarimadan so'ng jarima -1.0 ballga oshirildi!" if is_escalated else f"\n📌 Haftalik og'ir jarimalar holati: {weekly_count}/4"

            # SSE Notification
            if winner_user:
                await sse_manager.send_event(winner_user.telegram_id, "match_completed", {
                    "match_id": match.id,
                    "winner_id": winner_user.id,
                    "status": "completed",
                    "message": "Raqib o'yinni bekor qildi! Sizga texnik g'alaba yozildi (+5.0 Ball)."
                })
                await self._send_telegram_notification(
                    winner_user.telegram_id,
                    f"🏆 **TEXNIK G'ALABA!** (Match #{match.id})\n\n"
                    f"Raqib o'yinni bekor qildi (taslim bo'ldi)!\n"
                    f"⭐️ **Reytingingiz:** +5.0 ball (Joriy: {winner_user.elo_rating})"
                )

            if loser_user:
                await sse_manager.send_event(loser_user.telegram_id, "match_completed", {
                    "match_id": match.id,
                    "winner_id": winner_user.id if winner_user else None,
                    "status": "completed",
                    "penalty_ball": penalty,
                    "weekly_penalties_count": weekly_count,
                    "message": f"Siz o'yinni bekor qildingiz. Sizga texnik mag'lubiyat yozildi (-{penalty} Ball jarima)."
                })
                await self._send_telegram_notification(
                    loser_user.telegram_id,
                    f"❌ **TEXNIK MAG'LUBIYAT!** (Match #{match.id})\n\n"
                    f"Siz o'yinni muddatidan oldin bekor qildingiz.\n"
                    f"📉 **Reytingingiz:** -{penalty} ball jarima (Joriy: {loser_user.elo_rating}){escalation_warning}"
                )

            return True, f"O'yin bekor qilindi. Sizga -{penalty} ball jarima yozildi. (Haftalik jarimalar: {weekly_count}/4)", -penalty

    # ---------------------------------------------------------
    # 6. BACKGROUND MATCH SWEEPER (15-MIN TIMER TICK)
    # ---------------------------------------------------------
    def start_sweeper(self):
        """Starts the background match timer sweeper task."""
        if not self._running:
            self._running = True
            self._sweeper_task = asyncio.create_task(self._sweeper_loop())
            logger.info("BackgroundMatchSweeper task started.")

    def stop_sweeper(self):
        """Stops the background match timer sweeper."""
        self._running = False
        if self._sweeper_task:
            self._sweeper_task.cancel()
            logger.info("BackgroundMatchSweeper task stopped.")

    async def _sweeper_loop(self):
        """Monitors and auto-resolves matches exceeding the 15-minute deadline and matches queued players."""
        while self._running:
            try:
                await asyncio.sleep(5)  # Check every 5 seconds
                await self._sweep_expired_matches()
                await self._sweep_queued_players()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in match sweeper loop: {e}")

    async def _sweep_queued_players(self):
        """Periodically matches queued players whose wait time expanded the allowed rating window and purges stale players."""
        pairs_to_create = []
        async with self._lock:
            # 1. Purge stale/ghost players inactive for > 120s (e.g. closed browser)
            now = time.time()
            stale_uids = [uid for uid, p in self._queue.items() if (now - getattr(p, 'last_seen_at', p.joined_at)) > 120]
            for uid in stale_uids:
                logger.info(f"Purging stale queued player #{uid} (inactive for >120s)")
                del self._queue[uid]

            if len(self._queue) < 2:
                return

            players_snapshot = list(self._queue.values())
            for player in players_snapshot:
                if player.user_id not in self._queue:
                    continue
                matched_pair = self._find_best_match_unlocked(player)
                if matched_pair:
                    pairs_to_create.append(matched_pair)

        # Create matches and notify outside lock
        for p1, p2 in pairs_to_create:
            match = await self._create_match_in_db(p1, p2)
            if match:
                logger.info(f"Sweeper matched #{match.id}: {p1.in_game_name} vs {p2.in_game_name}")
                await self._notify_match_found(match, p1, p2)

    async def _sweep_expired_matches(self):
        """Finds active matches where expires_at <= NOW() and finalizes them."""
        async with AsyncSessionLocal() as session:
            stmt = select(Match).where(
                Match.status.in_(["lobby", "in_progress", "verifying"]),
                Match.expires_at.is_not(None),
                Match.expires_at <= func.now()
            )
            res = await session.execute(stmt)
            expired_matches = res.scalars().all()

            for match in expired_matches:
                logger.info(f"Sweeper processing expired match #{match.id} (status={match.status})")
                res_h = await session.execute(select(User).where(User.id == match.host_id))
                host_user = res_h.scalar_one_or_none()
                res_g = await session.execute(select(User).where(User.id == match.guest_id))
                guest_user = res_g.scalar_one_or_none()

                # Case 1: One player submitted a verified screenshot, opponent stayed silent
                if match.winner_id:
                    winner_user = host_user if match.winner_id == host_user.id else guest_user
                    loser_user = guest_user if winner_user == host_user else host_user

                    match.status = "completed"
                    match.ai_verified = True

                    w_kills = (match.host_score or 0) if (winner_user and host_user and winner_user.id == host_user.id) else (match.guest_score or 0)
                    l_kills = (match.guest_score or 0) if (winner_user and host_user and winner_user.id == host_user.id) else (match.host_score or 0)
                    w_fps = extract_fps(winner_user.device) if winner_user else None
                    l_fps = extract_fps(loser_user.device) if loser_user else None

                    earned_points = calculate_match_points(
                        winner_elo=winner_user.elo_rating if winner_user else 0.0,
                        loser_elo=loser_user.elo_rating if loser_user else 0.0,
                        winner_kills=w_kills,
                        loser_kills=l_kills,
                        winner_fps=w_fps,
                        loser_fps=l_fps
                    )

                    if winner_user:
                        earned_points, booster_mult = await apply_available_booster_if_any(session, winner_user, match.id, earned_points)

                    m_wpn = getattr(match, 'weapon', 'M416') or 'M416'
                    if winner_user:
                        update_user_match_points(winner_user, m_wpn, earned_points, is_win=True)
                    if loser_user:
                        # 0 points deducted on normal defeat as per user specification!
                        update_user_match_points(loser_user, m_wpn, 0.0, is_win=False)

                    await session.commit()
                    await self._notify_match_completion(match, winner_user, loser_user, match.host_score or 0, match.guest_score or 0, earned_points)

                # Case 2: AFK reported and time ran out -> Award win to reporter
                elif match.is_afk_reported and match.afk_reported_by_id:
                    winner_user = host_user if match.afk_reported_by_id == host_user.id else guest_user
                    loser_user = guest_user if winner_user == host_user else host_user

                    match.status = "completed"
                    match.winner_id = winner_user.id if winner_user else None
                    match.dispute_reason = "Raqib kirmagani sababli texnik g'alaba berildi."

                    penalty = 0.5
                    weekly_count = 1
                    is_escalated = False

                    m_wpn = getattr(match, 'weapon', 'M416') or 'M416'
                    if loser_user:
                        penalty, weekly_count, is_escalated = calculate_weekly_penalty(loser_user)
                        update_user_match_points(loser_user, m_wpn, -penalty, is_win=False, is_penalty=True)

                    if winner_user:
                        tech_win_points, _ = await apply_available_booster_if_any(session, winner_user, match.id, 5.0)
                        update_user_match_points(winner_user, m_wpn, tech_win_points, is_win=True)

                    await session.commit()
                    if winner_user:
                        await self._notify_technical_win(match, winner_user, loser_user, penalty=penalty, weekly_count=weekly_count, is_escalated=is_escalated)

                # Case 3: Neither player submitted any proof -> Expire/Cancel match
                else:
                    match.status = "expired"
                    match.dispute_reason = "16 daqiqa ichida hech kim o'yin natijasini yuklamadi."
                    await session.commit()

                    # SSE broadcast to reset client screens
                    event_data = {"match_id": match.id, "status": "expired", "reason": match.dispute_reason}
                    if host_user and guest_user:
                        await sse_manager.broadcast_match_event(host_user.telegram_id, guest_user.telegram_id, "match_cancelled", event_data)
                    elif host_user:
                        await sse_manager.send_event(host_user.telegram_id, "match_cancelled", event_data)

                    msg = "⌛ **Match vaqti (16 daqiqa) tugadi.** Hech kim natija yubormagani sababli o'yin bekor qilindi."
                    if host_user:
                        await self._send_telegram_notification(host_user.telegram_id, msg)
                    if guest_user:
                        await self._send_telegram_notification(guest_user.telegram_id, msg)

    # ---------------------------------------------------------
    # 7. TELEGRAM & SSE NOTIFICATIONS
    # ---------------------------------------------------------
    async def _notify_match_found(self, match: Match, p1: QueuedPlayer, p2: QueuedPlayer):
        """Sends match announcement via SSE and Telegram."""
        host = p1 if match.host_id == p1.user_id else p2
        guest = p2 if host == p1 else p1

        # SSE broadcast
        event_data = {
            "match_id": match.id,
            "status": "lobby",
            "weapon": match.weapon,
            "verifier_code": match.verifier_code,
            "host_name": host.in_game_name,
            "guest_name": guest.in_game_name,
            "expires_at": match.expires_at.isoformat()
        }
        await sse_manager.broadcast_match_event(host.telegram_id, guest.telegram_id, "match_found", event_data)

        # Telegram Message to Host
        host_msg = (
            f"🎮 **RAQIB TOPILDI! (Match #{match.id})**\n\n"
            f"👤 **Raqibingiz:** {guest.in_game_name} (PUBG ID: `{guest.pubg_id}`)\n"
            f"🔫 **Qurol:** {match.weapon}\n"
            f"👑 **Sizning rolingiz: HOST (Xona ochuvchi)**\n\n"
            f"⏳ **Umumiy vaqt:** 16 daqiqa (O'yin davomiyligi: maks 10 daqiqa)!\n"
            f"🛡️ **Anti-Cheat:** AI o'yinchi nikneymlari va pastki burchakdagi UTC vaqt tamg'asini avtomatik tekshiradi.\n\n"
            f"📌 **Qadamlar:**\n"
            f"1. PUBG Mobile'da Custom TDM (Warehouse) xonasi oching.\n"
            f"2. TMA yoki botga xona ID va parolini kiriting.\n"
            f"3. O'yin yakunida rasmiy natija jadvali va UTC vaqti ko'ringan skrinshotni yuboring."
        )
        await self._send_telegram_notification(host.telegram_id, host_msg)

        # Telegram Message to Guest
        guest_msg = (
            f"🎮 **RAQIB TOPILDI! (Match #{match.id})**\n\n"
            f"👤 **Raqibingiz:** {host.in_game_name} (PUBG ID: `{host.pubg_id}`)\n"
            f"🔫 **Qurol:** {match.weapon}\n"
            f"👥 **Sizning rolingiz: GUEST (Mehmon)**\n\n"
            f"⏳ **Umumiy vaqt:** 16 daqiqa (O'yin davomiyligi: maks 10 daqiqa)!\n"
            f"🛡️ **Anti-Cheat:** AI o'yinchi nikneymlari va pastki burchakdagi UTC vaqt tamg'asini avtomatik tekshiradi.\n\n"
            f"📌 **Qadamlar:**\n"
            f"1. Host xona ochib, ID va parolni yuborishini kuting.\n"
            f"2. Xonaga kiring va 1v1 jangni o'tkazing.\n"
            f"3. O'yin yakunida rasmiy natija jadvali va UTC vaqti ko'ringan skrinshotni yuboring."
        )
        await self._send_telegram_notification(guest.telegram_id, guest_msg)

    async def _notify_match_completion(self, match: Match, winner: User, loser: Optional[User], h_score: int, g_score: int, earned_points: float = 5.0):
        """Sends match result report to participants."""
        event_data = {
            "match_id": match.id,
            "status": "completed",
            "winner_id": winner.id,
            "winner_name": winner.in_game_name,
            "host_score": h_score,
            "guest_score": g_score,
            "earned_points": earned_points
        }
        guest_tg_id = loser.telegram_id if loser else winner.telegram_id
        await sse_manager.broadcast_match_event(winner.telegram_id, guest_tg_id, "match_completed", event_data)

        # Notify Winner
        await self._send_telegram_notification(
            winner.telegram_id,
            f"🏆 **TABRIKLAYMIZ! G'ALABA!** (Match #{match.id})\n\n"
            f"📊 **Hisob:** {h_score} — {g_score}\n"
            f"⭐️ **Reytingingiz:** +{earned_points} ball qo'shildi (Joriy: {winner.elo_rating})\n"
            f"✅ Natija AI Vision tomonidan muvaffaqiyatli tasdiqlandi."
        )

        # Notify Loser
        if loser:
            await self._send_telegram_notification(
                loser.telegram_id,
                f"💔 **MAG'LUBIYAT!** (Match #{match.id})\n\n"
                f"📊 **Hisob:** {h_score} — {g_score}\n"
                f"📉 **Reytingingiz:** 0 ball (Joriy: {loser.elo_rating})\n"
                f"Mag'lubiyat uchun ball ayrilmadi. Keyingi o'yinlarda omad tilaymiz!"
            )

    async def _notify_technical_win(self, match: Match, winner: User, loser: Optional[User], penalty: float = 0.5, weekly_count: int = 1, is_escalated: bool = False):
        """Notifies players of technical victory due to opponent absence."""
        await self._send_telegram_notification(
            winner.telegram_id,
            f"🏆 **TEXNIK G'ALABA!** (Match #{match.id})\n\n"
            f"Raqib o'yinga kirmagani sababli sizga g'alaba yozildi!\n"
            f"⭐️ **Reytingingiz:** +5.0 ball (Joriy: {winner.elo_rating})"
        )
        if loser:
            escalation_warning = "\n⚠️ **Diqqat:** Haftalik 4-jarimadan so'ng jarima -1.0 ballga oshirildi!" if is_escalated else f"\n📌 Haftalik og'ir jarimalar holati: {weekly_count}/4"
            await self._send_telegram_notification(
                loser.telegram_id,
                f"❌ **TEXNIK MAG'LUBIYAT!** (Match #{match.id})\n\n"
                f"O'yinga vaqtida kirmaganingiz sababli texnik mag'lubiyat hisoblandi.\n"
                f"📉 **Reytingingiz:** -{penalty} ball jarima (Joriy: {loser.elo_rating}){escalation_warning}"
            )

    async def _send_telegram_notification(self, telegram_id: int, text: str):
        """Sends message via Telegram bot safely with fallback for markdown entity errors."""
        try:
            from app.bot.bot import bot
            if bot is None:
                logger.debug(f"Bot instance is None. Skipping notification for {telegram_id}.")
                return
            try:
                await bot.send_message(chat_id=telegram_id, text=text, parse_mode="Markdown")
            except Exception:
                # Fallback to plain unformatted text
                await bot.send_message(chat_id=telegram_id, text=text)
        except Exception as e:
            logger.warning(f"Could not send Telegram message to {telegram_id}: {e}")

    async def get_user_match_history(self, telegram_id: int, limit: int = 20) -> list:
        """Returns recent completed matches for user from PostgreSQL DB in Ball format."""
        async with AsyncSessionLocal() as session:
            u_res = await session.execute(select(User).where(User.telegram_id == telegram_id))
            user = u_res.scalar_one_or_none()
            if not user:
                return []

            stmt = select(Match).where(
                or_(Match.host_id == user.id, Match.guest_id == user.id),
                Match.status.in_(["completed", "disputed"])
            ).order_by(Match.id.desc()).limit(limit)
            res = await session.execute(stmt)
            matches = res.scalars().all()

            history = []
            for m in matches:
                h_res = await session.execute(select(User).where(User.id == m.host_id))
                host = h_res.scalar_one_or_none()
                g_res = await session.execute(select(User).where(User.id == m.guest_id))
                guest = g_res.scalar_one_or_none()

                is_user_host = (m.host_id == user.id)
                won = (m.winner_id == user.id)

                h_ign = (host.in_game_name if host and host.in_game_name else None) or (user.in_game_name if is_user_host else (host.username if host and host.username else "HostPlayer"))
                g_ign = (guest.in_game_name if guest and guest.in_game_name else None) or (user.in_game_name if not is_user_host else (guest.username if guest and guest.username else "GuestPlayer"))
                h_ball = f"{(host.elo_rating if host and host.elo_rating is not None else 0.0):.1f} Ball"
                g_ball = f"{(guest.elo_rating if guest and guest.elo_rating is not None else 0.0):.1f} Ball"

                is_dispute = bool(m.dispute_reason)
                ball_delta = "+5.0 Ball" if won else ("-0.5 Ball" if is_dispute else "0.0 Ball")

                history.append({
                    "id": m.id,
                    "hostName": h_ign,
                    "hostInitials": h_ign[:2].upper() if h_ign else "H",
                    "hostBall": h_ball,
                    "guestName": g_ign,
                    "guestInitials": g_ign[:2].upper() if g_ign else "G",
                    "guestBall": g_ball,
                    "userRole": "host" if is_user_host else "guest",
                    "weapon": "M416",
                    "weaponDesc": "5.56mm • Avtomat",
                    "fps": "90 FPS",
                    "dateTime": m.created_at.strftime("%d Sentabr, %H:%M") if m.created_at else "Bugun",
                    "result": "victory" if won else "defeat",
                    "score": f"{m.host_score or 20} : {m.guest_score or 16}" if won else f"{m.host_score or 16} : {m.guest_score or 20}",
                    "ballDelta": ball_delta,
                    "map": "Warehouse TDM"
                })
            return history


# Global Singleton instance
matchmaking_service = MatchmakingService()

