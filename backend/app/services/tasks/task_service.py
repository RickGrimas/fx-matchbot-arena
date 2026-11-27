from datetime import datetime, timedelta
import json
import logging
import os
import re
from typing import List, Optional, Tuple
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.task import Task
from app.models.user_task import UserTask
from app.models.user import User
from app.models.system_setting import SystemSetting
from app.models.ai_log import AILog
from app.services.tasks.telegram_verifier import telegram_task_verifier
from app.services.tasks.ai_task_verifier import ai_task_verifier
from app.services.tasks.image_hash_service import image_hash_service

logger = logging.getLogger(__name__)


def extract_youtube_video_id(url: str, identifier: str = "") -> str:
    """
    Extracts an 11-character YouTube video ID from various formats:
      - 'https://youtube.com/shorts/cq-HqCrugPs?si=...' -> 'cq-HqCrugPs'
      - 'https://www.youtube.com/watch?v=cq-HqCrugPs' -> 'cq-HqCrugPs'
      - 'https://youtu.be/cq-HqCrugPs' -> 'cq-HqCrugPs'
      - 'https://www.youtube.com/embed/cq-HqCrugPs' -> 'cq-HqCrugPs'
      - Direct 11-char ID -> 'cq-HqCrugPs'
    Ignores non-11-char placeholder strings like 'vazifa'.
    """
    if identifier and re.match(r"^[a-zA-Z0-9_-]{11}$", identifier.strip()):
        return identifier.strip()
    if not url:
        return ""
    s = str(url).strip()
    patterns = [
        r"(?:youtube\.com\/shorts\/)([a-zA-Z0-9_-]{11})",
        r"(?:watch\?.*v=)([a-zA-Z0-9_-]{11})",
        r"(?:youtu\.be\/)([a-zA-Z0-9_-]{11})",
        r"(?:youtube\.com\/embed\/)([a-zA-Z0-9_-]{11})",
        r"(?:youtube\.com\/v\/)([a-zA-Z0-9_-]{11})",
        r"^([a-zA-Z0-9_-]{11})$"
    ]
    for p in patterns:
        m = re.search(p, s, flags=re.IGNORECASE)
        if m:
            return m.group(1)
    return ""


def normalize_task_url(target_url: str, task_type: str = "") -> str:
    """
    Bulletproof normalizer for mission URLs.
    Handles typos like 'https//', 'http//', 'https:/', '@handle', plain handles,
    and missing protocol prefixes.
    """
    if not target_url:
        return ""
    url = str(target_url).strip()
    if url.startswith("tg://"):
        return url

    # Strip all leading broken/duplicated protocol prefixes
    while re.match(r"^https?:?\/*", url, flags=re.IGNORECASE):
        cleaned = re.sub(r"^https?:?\/*", "", url, count=1, flags=re.IGNORECASE)
        if cleaned == url:
            break
        url = cleaned
    url = url.strip()

    clean_handle = url.lstrip("@").strip().rstrip("/")
    is_domain = "." in url or "/" in url

    if task_type == "instagram":
        if "instagram.com" in url.lower():
            handle = re.sub(r"^(www\.)?instagram\.com/?", "", url, flags=re.IGNORECASE).rstrip("/").strip()
            return f"https://www.instagram.com/{handle}/"
        return f"https://www.instagram.com/{clean_handle}/"

    elif task_type == "tiktok":
        # 1. Short links: vt.tiktok.com or vm.tiktok.com
        short_m = re.search(r"(?:www\.)?(?:vt|vm)\.tiktok\.com\/([a-zA-Z0-9_\-]+)", url, flags=re.IGNORECASE)
        if short_m:
            return f"https://vt.tiktok.com/{short_m.group(1)}"

        # 2. Video links: tiktok.com/@user/video/12345
        video_m = re.search(r"(?:www\.)?tiktok\.com\/@?([a-zA-Z0-9_\.\-]+)\/video\/(\d+)", url, flags=re.IGNORECASE)
        if video_m:
            return f"https://www.tiktok.com/@{video_m.group(1)}/video/{video_m.group(2)}"

        # 3. Standard profile links with domain
        if "tiktok.com" in url.lower():
            handle = re.sub(r"^(www\.)?tiktok\.com/?", "", url, flags=re.IGNORECASE).rstrip("/").strip()
            handle = handle.lstrip("@").strip()
            return f"https://www.tiktok.com/@{handle}"

        # 4. Pure handle or @handle
        return f"https://www.tiktok.com/@{clean_handle}"

    elif task_type == "telegram":
        if "t.me/" in url.lower() or "telegram.me/" in url.lower():
            handle = re.sub(r"^(www\.)?(t|telegram)\.me/?", "", url, flags=re.IGNORECASE).rstrip("/").strip()
            return f"https://t.me/{handle}"
        return f"https://t.me/{clean_handle}"

    elif task_type == "youtube":
        yt_id = extract_youtube_video_id(url, clean_handle)
        if yt_id:
            return f"https://www.youtube.com/watch?v={yt_id}"
        if not is_domain:
            return f"https://www.youtube.com/@{clean_handle}"
        return f"https://{url}"

    if url.startswith("http://") or url.startswith("https://"):
        return url
    return f"https://{url}"


class TaskService:
    def __init__(self):
        self._is_seeded: bool = False

    async def get_active_tasks_for_user(self, db: AsyncSession, user_id: int) -> List[dict]:
        """
        Retrieves all active tasks annotated with the specific user's progress/completion status.
        """
        # 1. Fetch all active tasks
        tasks_stmt = select(Task).where(Task.is_active == True).order_by(Task.sort_order.asc(), Task.id.asc())
        tasks_res = await db.execute(tasks_stmt)
        tasks = tasks_res.scalars().all()

        # 2. Fetch user's completion records
        user_tasks_stmt = select(UserTask).where(UserTask.user_id == user_id)
        user_tasks_res = await db.execute(user_tasks_stmt)
        user_tasks_map = {ut.task_id: ut for ut in user_tasks_res.scalars().all()}

        results = []
        for t in tasks:
            user_record = user_tasks_map.get(t.id)
            
            status = "not_started"
            started_at_iso = None
            completed_at_iso = None
            seconds_remaining = 0

            if user_record:
                status = user_record.status
                if user_record.started_at:
                    started_at_iso = user_record.started_at.isoformat()
                    # Calculate remaining timer if in_progress
                    if status == "in_progress" and t.timer_seconds > 0:
                        elapsed = (datetime.utcnow() - user_record.started_at).total_seconds()
                        seconds_remaining = max(0, int(t.timer_seconds - elapsed))
                if user_record.completed_at:
                    completed_at_iso = user_record.completed_at.isoformat()

            # If task limit has been reached and user has NOT completed it, hide it from active list
            if t.target_limit > 0 and t.current_completions >= t.target_limit and status != "completed":
                continue

            results.append({
                "id": t.id,
                "title": t.title,
                "description": t.description,
                "task_type": t.task_type,
                "action_type": t.action_type,
                "sponsor_name": t.sponsor_name,
                "verification_method": t.verification_method,
                "target_url": normalize_task_url(t.target_url, t.task_type),
                "target_identifier": extract_youtube_video_id(t.target_url, t.target_identifier) if t.task_type == "youtube" else t.target_identifier,
                "target_limit": t.target_limit,
                "current_completions": t.current_completions,
                "reward_coins": t.reward_coins,
                "reward_spin_tickets": t.reward_spin_tickets,
                "required_watch_seconds": t.required_watch_seconds,
                "timer_seconds": t.timer_seconds,
                "icon": t.icon,
                "badge_text": t.badge_text,
                "status": status,
                "started_at": started_at_iso,
                "completed_at": completed_at_iso,
                "seconds_remaining": seconds_remaining
            })

        return results

    async def start_task(self, db: AsyncSession, user_id: int, task_id: int) -> dict:
        """Marks a task as in_progress and records started_at timestamp."""
        task_stmt = select(Task).where(and_(Task.id == task_id, Task.is_active == True))
        t_res = await db.execute(task_stmt)
        task = t_res.scalar_one_or_none()
        if not task:
            return {"success": False, "message": "Vazifa topilmadi yoki nofaol holatda"}

        # Check target limit
        if task.target_limit > 0 and task.current_completions >= task.target_limit:
            return {"success": False, "message": "Ushbu homiylik vazifasi o'z limitiga yetgan va yakunlangan."}

        ut_stmt = select(UserTask).where(and_(UserTask.user_id == user_id, UserTask.task_id == task_id))
        ut_res = await db.execute(ut_stmt)
        user_task = ut_res.scalar_one_or_none()

        if user_task and user_task.status == "completed":
            return {"success": False, "message": "Ushbu vazifa allaqachon bajarilgan"}

        now = datetime.utcnow()
        if not user_task:
            user_task = UserTask(
                user_id=user_id,
                task_id=task_id,
                status="in_progress",
                started_at=now,
                attempts_count=1
            )
            db.add(user_task)
        else:
            user_task.status = "in_progress"
            user_task.started_at = now
            user_task.attempts_count += 1

        await db.commit()
        await db.refresh(user_task)

        return {
            "success": True,
            "status": "in_progress",
            "started_at": user_task.started_at.isoformat(),
            "timer_seconds": task.timer_seconds,
            "target_url": task.target_url
        }

    async def _award_rewards(self, db: AsyncSession, user_id: int, task: Task) -> Tuple[int, int]:
        """Awards coins and bonus spins to the user."""
        u_stmt = select(User).where(User.id == user_id)
        u_res = await db.execute(u_stmt)
        user = u_res.scalar_one_or_none()
        if not user:
            return 0, 0

        user.coins += task.reward_coins
        user.lifetime_coins = (user.lifetime_coins or 0) + task.reward_coins
        user.bonus_spins += task.reward_spin_tickets
        return user.coins, user.bonus_spins

    async def _process_task_completion(
        self,
        db: AsyncSession,
        user: User,
        task: Task,
        user_task: UserTask,
        image_bytes: Optional[bytes] = None
    ) -> Tuple[int, int]:
        """
        Unified completion processor:
        - Increments task.current_completions
        - Assigns user_task.order_index
        - Saves proof screenshot to static/uploads/tasks/task_{task_id}/
        - Enforces target_limit and auto-switches to next queued task if reached
        - Awards user coins and bonus_spins
        """
        now = datetime.utcnow()
        user_task.status = "completed"
        user_task.completed_at = now

        # Increment completions counter and set order index
        task.current_completions += 1
        user_task.order_index = task.current_completions

        # Save screenshot locally if provided
        if image_bytes:
            try:
                base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
                task_dir = os.path.join(base_dir, "static", "uploads", "tasks", f"task_{task.id}")
                os.makedirs(task_dir, exist_ok=True)

                filename = f"proof_{user_task.order_index:04d}_{user.telegram_id}.jpg"
                file_path = os.path.join(task_dir, filename)

                with open(file_path, "wb") as f:
                    f.write(image_bytes)

                user_task.local_screenshot_path = file_path
                user_task.screenshot_url = f"/static/uploads/tasks/task_{task.id}/{filename}"
            except Exception as save_err:
                logger.error(f"Failed to save task proof image to disk: {save_err}")

        # Check target limit reached
        if task.target_limit > 0 and task.current_completions >= task.target_limit:
            task.is_active = False
            task.status = "completed_limit"
            logger.info(f"Task #{task.id} ('{task.title}') reached target limit ({task.target_limit}). Deactivated.")

            # Auto-switch to next queued task if enabled
            if task.is_auto_switch:
                next_stmt = select(Task).where(
                    and_(Task.status == "queued", Task.is_active == False)
                ).order_by(Task.queue_order.asc(), Task.id.asc())
                next_res = await db.execute(next_stmt)
                next_task = next_res.scalars().first()
                if next_task:
                    next_task.is_active = True
                    next_task.status = "active"
                    logger.info(f"Auto-switched from task #{task.id} to next queued task #{next_task.id} ('{next_task.title}')")

        # Award user rewards
        new_coins, new_spins = await self._award_rewards(db, user.id, task)
        return new_coins, new_spins

    async def verify_telegram(self, db: AsyncSession, user: User, task_id: int) -> dict:
        """Verifies Telegram channel or group membership."""
        t_stmt = select(Task).where(and_(Task.id == task_id, Task.is_active == True))
        t_res = await db.execute(t_stmt)
        task = t_res.scalar_one_or_none()
        if not task or task.task_type != "telegram":
            return {"success": False, "message": "Telegram vazifasi topilmadi"}

        # Check target limit
        if task.target_limit > 0 and task.current_completions >= task.target_limit:
            return {"success": False, "message": "Ushbu vazifa o'z limitiga yetgan va yakunlangan."}

        ut_stmt = select(UserTask).where(and_(UserTask.user_id == user.id, UserTask.task_id == task_id))
        ut_res = await db.execute(ut_stmt)
        user_task = ut_res.scalar_one_or_none()

        if user_task and user_task.status == "completed":
            return {"success": False, "message": "Ushbu vazifa allaqachon bajarilgan"}

        # Perform live verification via bot
        chat_id = task.target_identifier or task.target_url
        is_member, message = await telegram_task_verifier.verify_chat_membership(
            chat_identifier=chat_id,
            telegram_id=user.telegram_id
        )

        if not is_member:
            return {"success": False, "message": message}

        now = datetime.utcnow()
        if not user_task:
            user_task = UserTask(
                user_id=user.id,
                task_id=task_id,
                status="in_progress",
                started_at=now,
                attempts_count=1
            )
            db.add(user_task)

        new_coins, new_spins = await self._process_task_completion(
            db=db,
            user=user,
            task=task,
            user_task=user_task,
            image_bytes=None
        )
        await db.commit()

        return {
            "success": True,
            "message": "Vazifa a'lo darajada bajarildi! Mukofot hisobingizga qo'shildi.",
            "reward_coins": task.reward_coins,
            "reward_spin_tickets": task.reward_spin_tickets,
            "total_coins": new_coins,
            "total_bonus_spins": new_spins,
            "order_index": user_task.order_index
        }

    async def verify_youtube(self, db: AsyncSession, user: User, task_id: int, watched_seconds: int) -> dict:
        """Verifies YouTube in-app watch completion."""
        t_stmt = select(Task).where(and_(Task.id == task_id, Task.is_active == True))
        t_res = await db.execute(t_stmt)
        task = t_res.scalar_one_or_none()
        if not task or task.task_type != "youtube":
            return {"success": False, "message": "YouTube vazifasi topilmadi"}

        # Check target limit
        if task.target_limit > 0 and task.current_completions >= task.target_limit:
            return {"success": False, "message": "Ushbu vazifa o'z limitiga yetgan va yakunlangan."}

        ut_stmt = select(UserTask).where(and_(UserTask.user_id == user.id, UserTask.task_id == task_id))
        ut_res = await db.execute(ut_stmt)
        user_task = ut_res.scalar_one_or_none()

        if user_task and user_task.status == "completed":
            return {"success": False, "message": "Ushbu vazifa allaqachon bajarilgan"}

        now = datetime.utcnow()
        if not user_task:
            user_task = UserTask(
                user_id=user.id,
                task_id=task_id,
                status="in_progress",
                started_at=now - timedelta(seconds=max(0, watched_seconds)),
                attempts_count=1
            )
            db.add(user_task)
            await db.flush()
        elif not user_task.started_at:
            user_task.started_at = now - timedelta(seconds=max(0, watched_seconds))

        # Check watch duration
        if watched_seconds < task.required_watch_seconds:
            return {
                "success": False,
                "message": f"Videoni kamida {task.required_watch_seconds} soniya tomosha qilishingiz kerak ({watched_seconds} soniya ko'rildi)."
            }

        new_coins, new_spins = await self._process_task_completion(
            db=db,
            user=user,
            task=task,
            user_task=user_task,
            image_bytes=None
        )
        await db.commit()

        return {
            "success": True,
            "message": "YouTube video tomoshasi tasdiqlandi! Mukofot berildi.",
            "reward_coins": task.reward_coins,
            "reward_spin_tickets": task.reward_spin_tickets,
            "total_coins": new_coins,
            "total_bonus_spins": new_spins,
            "order_index": user_task.order_index
        }

    async def verify_timer(self, db: AsyncSession, user: User, task_id: int) -> dict:
        """Verifies wait-timer task completion after required timer_seconds elapsed."""
        t_stmt = select(Task).where(and_(Task.id == task_id, Task.is_active == True))
        t_res = await db.execute(t_stmt)
        task = t_res.scalar_one_or_none()
        if not task:
            return {"success": False, "message": "Vazifa topilmadi yoki faol emas"}

        # Check target limit
        if task.target_limit > 0 and task.current_completions >= task.target_limit:
            return {"success": False, "message": "Ushbu vazifa o'z limitiga yetgan va yakunlangan."}

        ut_stmt = select(UserTask).where(and_(UserTask.user_id == user.id, UserTask.task_id == task_id))
        ut_res = await db.execute(ut_stmt)
        user_task = ut_res.scalar_one_or_none()

        if user_task and user_task.status == "completed":
            return {"success": False, "message": "Ushbu vazifa allaqachon bajarilgan"}

        now = datetime.utcnow()
        if not user_task:
            user_task = UserTask(
                user_id=user.id,
                task_id=task_id,
                status="in_progress",
                started_at=now,
                attempts_count=1
            )
            db.add(user_task)
            await db.flush()
        elif not user_task.started_at:
            user_task.started_at = now

        # Check elapsed timer seconds (with 2 seconds grace period for network jitter)
        required_sec = task.timer_seconds or 15
        elapsed = (now - user_task.started_at).total_seconds()
        if elapsed < (required_sec - 2):
            remaining = int(required_sec - elapsed)
            return {
                "success": False,
                "message": f"Kutish vaqti hali tugamadi ({remaining} soniya qoldi). Iltimos sahifada bo'ling."
            }

        new_coins, new_spins = await self._process_task_completion(
            db=db,
            user=user,
            task=task,
            user_task=user_task,
            image_bytes=None
        )
        await db.commit()

        return {
            "success": True,
            "message": "Kutish taymeri muvaffaqiyatli yakunlandi! Mukofot berildi.",
            "reward_coins": task.reward_coins,
            "reward_spin_tickets": task.reward_spin_tickets,
            "total_coins": new_coins,
            "total_bonus_spins": new_spins,
            "order_index": user_task.order_index
        }

    async def verify_screenshot(
        self,
        db: AsyncSession,
        user: User,
        task_id: int,
        image_bytes: bytes,
        language: str = "uz"
    ) -> dict:
        """
        Anti-fraud pipeline:
        1. Limit check: verifies task has not exceeded client-assigned target_limit.
        2. Timer check: verifies that user actually waited minimum timer_seconds after starting.
        3. Perceptual Image Hash: detects duplicates to stop shared/re-uploaded screenshots before AI call.
        4. GPT-4o-mini Vision: checks target handle and action_type (follow or like).
        5. Saves screenshot locally and assigns order_index for client proof export.
        """
        t_stmt = select(Task).where(and_(Task.id == task_id, Task.is_active == True))
        t_res = await db.execute(t_stmt)
        task = t_res.scalar_one_or_none()
        if not task:
            return {"success": False, "message": "Vazifa topilmadi"}

        # Check target limit
        if task.target_limit > 0 and task.current_completions >= task.target_limit:
            return {"success": False, "message": "Ushbu vazifa o'z limitiga yetgan va yakunlangan."}

        ut_stmt = select(UserTask).where(and_(UserTask.user_id == user.id, UserTask.task_id == task_id))
        ut_res = await db.execute(ut_stmt)
        user_task = ut_res.scalar_one_or_none()

        if user_task and user_task.status == "completed":
            return {"success": False, "message": "Ushbu vazifa allaqachon bajarilgan"}

        if not user_task or not user_task.started_at:
            return {"success": False, "message": "Avval vazifani 'Boshlash' tugmasi orqali faollashtiring"}

        # 1. Minimum timer check (anti-bot rush)
        now = datetime.utcnow()
        elapsed = (now - user_task.started_at).total_seconds()
        min_seconds = max(10, task.timer_seconds)
        if elapsed < min_seconds:
            remaining = int(min_seconds - elapsed)
            return {
                "success": False,
                "message": f"Iltimos sahifaga o'tib amallarni bajaring. Yana {remaining} soniyadan so'ng skrinshot yuklashingiz mumkin."
            }

        # 2. Duplicate Image Hash Check (Anti-Cheat / Anti-Duplicate)
        image_sha = image_hash_service.calculate_sha256(image_bytes)
        image_dhash = image_hash_service.calculate_dhash(image_bytes)

        # Check if identical image was already used by ANY user for a completed task
        dup_stmt = select(UserTask).where(
            and_(
                UserTask.screenshot_hash == image_sha,
                UserTask.status == "completed",
                UserTask.user_id != user.id
            )
        )
        dup_res = await db.execute(dup_stmt)
        if dup_res.scalar_one_or_none():
            logger.warning(f"Duplicate screenshot detected! User {user.id} tried re-using hash {image_sha}")
            return {
                "success": False,
                "message": "Firibgarlik aniqlandi: Ushbu skrinshot boshqa foydalanuvchi tomonidan allaqachon ishlatilgan!"
            }

        # Check if AI Vision is enabled by Admin
        ai_st_res = await db.execute(select(SystemSetting).where(SystemSetting.key == "ai_settings"))
        ai_st = ai_st_res.scalar_one_or_none()
        vision_enabled = True
        custom_prompt_addon = None
        if ai_st and ai_st.value_json:
            try:
                ai_data = json.loads(ai_st.value_json)
                vision_enabled = ai_data.get("vision_enabled", True)
                custom_prompt_addon = ai_data.get("vision_prompt_text")
            except Exception:
                pass

        if not vision_enabled:
            user_task.status = "pending_review"
            user_task.screenshot_hash = image_sha
            await db.commit()
            return {
                "success": True,
                "status": "pending_review",
                "message": "Skrinshot qabul qilindi. AI tekshiruvi vaqtincha to'xtatilgan, ma'muriyat ko'rib chiqqach mukofot beriladi."
            }

        # 3. Clean Target Identifier & AI Vision Analysis via GPT-4o-mini
        target_name = (task.target_identifier or "").strip().lstrip("@")
        if not target_name and task.target_url:
            path_part = task.target_url.split("?")[0].rstrip("/")
            candidate = path_part.split("/")[-1].lstrip("@")
            if candidate and len(candidate) > 2 and not candidate.startswith("http"):
                target_name = candidate
        if not target_name:
            target_name = task.title

        is_verified, reason, full_ai_log = await ai_task_verifier.verify_social_screenshot(
            image_bytes=image_bytes,
            target_identifier=target_name,
            task_type=task.task_type,
            action_type=task.action_type or "account_follow",
            language=language,
            custom_prompt_addon=custom_prompt_addon
        )

        user_task.screenshot_hash = image_sha
        user_task.ai_response_log = json.dumps(full_ai_log, ensure_ascii=False)

        # Log to AILog table for Super Admin Audit & Anti-Fraud telemetriyasi
        try:
            ai_log_entry = AILog(
                user_id=user.id,
                agent_type="openai_vision_tasks",
                prompt_summary=f"Task #{task.id} ({task.title}) | Type: {task.task_type} | Target: @{target_name}",
                response_summary=f"Verified: {is_verified} | Confidence: {full_ai_log.get('confidence_score', 0.0)} | Reason: {reason}",
                status="approved" if is_verified else "flagged"
            )
            db.add(ai_log_entry)
        except Exception as log_err:
            logger.warning(f"Failed to record AILog entry: {log_err}")

        if not is_verified:
            user_task.status = "failed"
            await db.commit()
            return {
                "success": False,
                "message": reason or "Skrinshotda obuna yoki like holati tasdiqlanmadi. Iltimos, haqiqiy obuna/like skrinshotini yuklang."
            }

        # Success: Award user & process completion (save screenshot file & increment counter)
        new_coins, new_spins = await self._process_task_completion(
            db=db,
            user=user,
            task=task,
            user_task=user_task,
            image_bytes=image_bytes
        )
        await db.commit()

        return {
            "success": True,
            "message": "AI muvaffaqiyatli tasdiqladi! Mukofot hisobingizga o'tkazildi.",
            "reward_coins": task.reward_coins,
            "reward_spin_tickets": task.reward_spin_tickets,
            "total_coins": new_coins,
            "total_bonus_spins": new_spins,
            "order_index": user_task.order_index
        }

    async def seed_initial_tasks(self, db: AsyncSession) -> int:
        """Seeds default PUBG eSports social and gameplay missions if empty."""
        if getattr(self, "_is_seeded", False):
            return 0

        stmt = select(Task.id).limit(1)
        res = await db.execute(stmt)
        if res.scalar_one_or_none() is not None:
            self._is_seeded = True
            return 0  # Already seeded

        default_tasks = [
            Task(
                title="Apex Vanguard Rasmiy Telegram Kanali",
                description="Turnir yangiliklari, xonalar ID va parollarini birinchi bo'lib bilish uchun kanalga a'zo bo'ling.",
                task_type="telegram",
                verification_method="telegram_bot",
                target_url="https://t.me/apex_vanguard_pubg",
                target_identifier="@apex_vanguard_pubg",
                reward_coins=1000,
                reward_spin_tickets=2,
                icon="send",
                badge_text="OFFICIAL",
                sort_order=1
            ),
            Task(
                title="PUBG Mobile Masters Highlight Videosi",
                description="M416 turniri eng qaynoq lahzalarini 30 soniya davomida tomosha qiling.",
                task_type="youtube",
                action_type="video_watch",
                verification_method="youtube_inapp",
                target_url="https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                target_identifier="dQw4w9WgXcQ",
                reward_coins=750,
                reward_spin_tickets=1,
                required_watch_seconds=30,
                icon="smart_display",
                badge_text="HOT",
                sort_order=2
            ),
            Task(
                title="Rasmiy Instagram Sahifamizga Obuna Bo'ling",
                description="@apex_vanguard_esports Instagram sahifasiga follow bosing va obuna skrinshotini yuklang.",
                task_type="instagram",
                verification_method="ai_screenshot",
                target_url="https://instagram.com/apex_vanguard_esports",
                target_identifier="apex_vanguard_esports",
                reward_coins=1500,
                reward_spin_tickets=3,
                timer_seconds=20,
                icon="photo_camera",
                badge_text="VIP",
                sort_order=3
            ),
            Task(
                title="TikTok Hamjamiyatiga Qo'shiling",
                description="@pubg_apex_arena TikTok profiliga follow bosing va tasdiqlovchi skrinshotni yuboring.",
                task_type="tiktok",
                verification_method="ai_screenshot",
                target_url="https://www.tiktok.com/@pubg_apex_arena",
                target_identifier="pubg_apex_arena",
                reward_coins=1200,
                reward_spin_tickets=2,
                timer_seconds=20,
                icon="music_note",
                badge_text="NEW",
                sort_order=4
            )
        ]

        for t in default_tasks:
            db.add(t)

        await db.commit()
        self._is_seeded = True
        return len(default_tasks)


task_service = TaskService()
