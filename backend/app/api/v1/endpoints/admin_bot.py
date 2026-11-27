import asyncio
import io
import json
import logging
import os
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks, Request, UploadFile, File, Form
try:
    import pypdf
except ImportError:
    pypdf = None

try:
    import docx
except ImportError:
    docx = None

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db, AsyncSessionLocal
from app.core.security import (
    get_current_admin,
    require_permission,
    log_admin_action
)
from app.models.admin_user import AdminUser
from app.models.system_setting import SystemSetting
from app.models.user import User
from app.schemas.admin import (
    AIMasterSwitchRequest,
    BotMenuUpdateRequest,
    BroadcastMessageRequest,
    MandatorySubscriptionUpdateRequest,
    ChannelTestRequest
)
from app.schemas.referral import ReferralSettingsSchema
from app.services.bot_menu_service import bot_menu_service, clean_url, DEFAULT_BOT_MENU
from app.services.mandatory_subscription_service import mandatory_sub_service
from app.services.referral_service import referral_service
from app.core.config import settings
from app.services.ai.prompts import (
    REFEREE_SUPERVISOR_SYSTEM_PROMPT
)
from app.services.tasks.ai_task_verifier import TASK_VISION_SYSTEM_PROMPT

router = APIRouter()
logger = logging.getLogger(__name__)


# --- 1. AI Master Switches & Prompt Management ---
@router.get("/ai-settings")
async def get_ai_settings(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_ai"))
):
    """Retrieve AI Master ON/OFF switches and system prompt settings."""
    default_settings = {
        "deepseek_enabled": True,
        "vision_enabled": True,
        "deepseek_prompt_mode": "text",
        "deepseek_prompt_text": REFEREE_SUPERVISOR_SYSTEM_PROMPT,
        "deepseek_file_path": None,
        "deepseek_file_name": None,
        "deepseek_file_size": 0,
        "deepseek_file_content": None,
        "deepseek_is_locked": True,
        "vision_prompt_mode": "text",
        "vision_prompt_text": TASK_VISION_SYSTEM_PROMPT,
        "vision_file_path": None,
        "vision_file_name": None,
        "vision_file_size": 0,
        "vision_file_content": None,
        "vision_is_locked": True,
    }

    stmt = select(SystemSetting).where(SystemSetting.key == "ai_settings")
    res = await db.execute(stmt)
    st = res.scalar_one_or_none()
    if not st or not st.value_json:
        return default_settings

    try:
        settings_dict = json.loads(st.value_json)
    except Exception:
        return default_settings

    for k, v in default_settings.items():
        if k not in settings_dict or settings_dict[k] is None:
            settings_dict[k] = v

    if not settings_dict.get("deepseek_prompt_text"):
        settings_dict["deepseek_prompt_text"] = REFEREE_SUPERVISOR_SYSTEM_PROMPT
    if not settings_dict.get("vision_prompt_text") or "match" in settings_dict.get("vision_prompt_text", "").lower():
        settings_dict["vision_prompt_text"] = TASK_VISION_SYSTEM_PROMPT

    return settings_dict


@router.put("/ai-settings")
async def update_ai_settings(
    data: AIMasterSwitchRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_ai"))
):
    """Update AI Master switches (DeepSeek Chat & Vision Anti-Cheat) and prompt configurations."""
    settings_dict = data.model_dump()
    if not settings_dict.get("deepseek_prompt_text"):
        settings_dict["deepseek_prompt_text"] = REFEREE_SUPERVISOR_SYSTEM_PROMPT
    if not settings_dict.get("vision_prompt_text"):
        settings_dict["vision_prompt_text"] = TASK_VISION_SYSTEM_PROMPT

    stmt = select(SystemSetting).where(SystemSetting.key == "ai_settings")
    res = await db.execute(stmt)
    st = res.scalar_one_or_none()

    if st:
        st.value_json = json.dumps(settings_dict, ensure_ascii=False)
        st.updated_by = admin.username or str(admin.telegram_id)
    else:
        st = SystemSetting(
            key="ai_settings",
            value_json=json.dumps(settings_dict, ensure_ascii=False),
            updated_by=admin.username or str(admin.telegram_id)
        )
        db.add(st)

    await db.commit()
    await log_admin_action(
        db,
        action="UPDATE_AI_SETTINGS",
        target="AI Master Switch",
        details=f"DeepSeek: {data.deepseek_enabled}, Vision: {data.vision_enabled}",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=request.client.host if request.client else None
    )
    return {"status": "success", "ai_settings": settings_dict}


@router.post("/upload-prompt-file")
async def upload_prompt_file(
    file: UploadFile = File(...),
    agent_type: str = Form("deepseek"),
    request: Request = None,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_ai"))
):
    """Upload prompt file for DeepSeek or Vision agent and extract its text content."""
    if not file or not file.filename:
        raise HTTPException(status_code=400, detail="Fayl tanlanmagan")

    safe_filename = os.path.basename(file.filename.strip())
    if not safe_filename or safe_filename in (".", ".."):
        raise HTTPException(status_code=400, detail="Yaroqsiz fayl nomi")

    ext = os.path.splitext(safe_filename)[1].lower()
    allowed_exts = {".txt", ".md", ".json", ".pdf", ".docx"}
    if ext not in allowed_exts:
        raise HTTPException(
            status_code=400,
            detail=f"Qo'llab-quvvatlanmaydigan fayl turi: {ext}. Faqat .txt, .md, .json, .pdf, .docx ruxsat etiladi."
        )

    base_dir = Path(__file__).resolve().parent.parent.parent.parent
    upload_dir = base_dir / "uploads" / "ai_prompts"
    upload_dir.mkdir(parents=True, exist_ok=True)

    file_path = upload_dir / safe_filename

    max_prompt_bytes = 10 * 1024 * 1024  # 10 MB
    chunk_size = 64 * 1024
    chunks = []
    file_size = 0
    while True:
        chunk = await file.read(chunk_size)
        if not chunk:
            break
        file_size += len(chunk)
        if file_size > max_prompt_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Prompt fayli hajmi 10 MB dan oshmasligi kerak."
            )
        chunks.append(chunk)
    content_bytes = b"".join(chunks)

    with open(file_path, "wb") as f:
        f.write(content_bytes)

    extracted_text = ""

    try:
        if ext in [".txt", ".md", ".json"]:
            extracted_text = content_bytes.decode("utf-8", errors="ignore")
        elif ext == ".pdf":
            if pypdf:
                reader = pypdf.PdfReader(io.BytesIO(content_bytes))
                pages_text = [page.extract_text() for page in reader.pages if page.extract_text()]
                extracted_text = "\n".join(pages_text)
            else:
                raw_str = content_bytes.decode("latin-1", errors="ignore")
                matches = re.findall(r'\((.*?)\)\s*Tj', raw_str)
                extracted_text = "\n".join(matches) if matches else re.sub(r'[^\x20-\x7E\n\r\t]', '', raw_str)
        elif ext == ".docx":
            if docx:
                doc = docx.Document(io.BytesIO(content_bytes))
                paragraphs = [p.text for p in doc.paragraphs if p.text]
                extracted_text = "\n".join(paragraphs)
            else:
                try:
                    with zipfile.ZipFile(io.BytesIO(content_bytes)) as z:
                        xml_content = z.read("word/document.xml").decode("utf-8", errors="ignore")
                        extracted_text = re.sub(r'<[^>]+>', ' ', xml_content)
                        extracted_text = re.sub(r'\s+', ' ', extracted_text).strip()
                except Exception:
                    extracted_text = content_bytes.decode("utf-8", errors="ignore")
        else:
            extracted_text = content_bytes.decode("utf-8", errors="ignore")
    except Exception as e:
        extracted_text = f"Faylni o'qishda xatolik yuz berdi: {str(e)}"

    saved_path = f"uploads/ai_prompts/{safe_filename}"

    await log_admin_action(
        db,
        action="UPLOAD_PROMPT_FILE",
        target=f"Agent: {agent_type}",
        details=f"Fayl: {safe_filename}, hajmi: {file_size} bytes",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=request.client.host if request and request.client else None
    )

    return {
        "status": "success",
        "file_name": safe_filename,
        "file_size": file_size,
        "file_path": saved_path,
        "file_content": extracted_text
    }


# --- 2. Telegram Bot Menu Buttons Management ---
@router.get("/menu")
async def get_bot_menu(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_bot"))
):
    """Get Telegram Bot custom menu buttons."""
    stmt = select(SystemSetting).where(SystemSetting.key == "bot_menu")
    res = await db.execute(stmt)
    st = res.scalar_one_or_none()
    
    server_default_url = clean_url(getattr(settings, "MINI_APP_URL", "https://fxtdm-frontend.onrender.com"))
    
    if not st or not st.value_json:
        buttons = bot_menu_service.get_menu_buttons()
    else:
        try:
            buttons = json.loads(st.value_json)
        except Exception:
            buttons = bot_menu_service.get_menu_buttons()

    return {
        "buttons": buttons,
        "server_default_url": server_default_url,
        "available_actions": [
            {"value": "ai_assistant", "label": "🤖 AI Yordamchi"},
            {"value": "referrals", "label": "👥 Do'stlarni Taklif Qilish (Referal)"},
            {"value": "settings", "label": "⚙️ Sozlamalar va Til"},
            {"value": "rules", "label": "📖 Qoidalar va Qo'llanma"},
            {"value": "profile", "label": "👤 Foydalanuvchi Profili"},
            {"value": "leaderboard", "label": "🏆 Global Reyting"},
            {"value": "play", "label": "🎮 1v1 Arena O'ynash"}
        ]
    }


@router.put("/menu")
async def update_bot_menu(
    data: BotMenuUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_bot"))
):
    """Update Telegram Bot menu buttons and apply live changes to bot cache."""
    raw_buttons = [b.model_dump() for b in data.buttons]
    
    # Auto-clean and sanitize all buttons
    sanitized_buttons = []
    for btn in raw_buttons:
        item = dict(btn)
        btype = item.get("button_type", "action")
        payload = (item.get("payload") or "").strip()
        
        if btype == "webapp":
            item["payload"] = clean_url(payload)
        elif btype == "action" and not payload:
            item["payload"] = "play"
        elif btype == "url" and payload and not payload.startswith("http"):
            item["payload"] = "https://" + payload
            
        sanitized_buttons.append(item)

    # Save to database
    stmt = select(SystemSetting).where(SystemSetting.key == "bot_menu")
    res = await db.execute(stmt)
    st = res.scalar_one_or_none()

    json_str = json.dumps(sanitized_buttons, ensure_ascii=False)
    if st:
        st.value_json = json_str
        st.updated_by = admin.username or str(admin.telegram_id)
    else:
        st = SystemSetting(
            key="bot_menu",
            value_json=json_str,
            updated_by=admin.username or str(admin.telegram_id)
        )
        db.add(st)

    await db.commit()

    # Synchronize bot runtime cache
    bot_menu_service.set_menu(sanitized_buttons)

    await log_admin_action(
        db,
        action="UPDATE_BOT_MENU",
        target="Telegram Bot Menu",
        details=f"{len(sanitized_buttons)} ta tugma sozlamalari yangilandi va botga qo'llandi",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=request.client.host if request.client else None
    )
    return {"status": "success", "buttons": sanitized_buttons}


@router.post("/menu/reset")
async def reset_bot_menu(
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_bot"))
):
    """Reset Telegram Bot menu buttons to factory working defaults."""
    default_buttons = bot_menu_service.reset_to_defaults()

    stmt = select(SystemSetting).where(SystemSetting.key == "bot_menu")
    res = await db.execute(stmt)
    st = res.scalar_one_or_none()

    json_str = json.dumps(default_buttons, ensure_ascii=False)
    if st:
        st.value_json = json_str
        st.updated_by = admin.username or str(admin.telegram_id)
    else:
        st = SystemSetting(
            key="bot_menu",
            value_json=json_str,
            updated_by=admin.username or str(admin.telegram_id)
        )
        db.add(st)

    await db.commit()

    await log_admin_action(
        db,
        action="RESET_BOT_MENU",
        target="Telegram Bot Menu",
        details="Bot menyu tugmalari standart holatga tiklandi",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=request.client.host if request.client else None
    )
    return {"status": "success", "buttons": default_buttons}


# --- 3. Telegram Broadcast Mailing (Background Worker with Chunking & Progress Tracking) ---
async def _save_broadcast_progress(session: AsyncSession, progress_data: dict):
    """Helper to persist live broadcast progress in SystemSetting."""
    try:
        stmt = select(SystemSetting).where(SystemSetting.key == "broadcast_progress")
        res = await session.execute(stmt)
        st = res.scalar_one_or_none()
        json_val = json.dumps(progress_data, ensure_ascii=False)
        if st:
            st.value_json = json_val
            st.updated_at = datetime.utcnow()
        else:
            st = SystemSetting(key="broadcast_progress", value_json=json_val)
            session.add(st)
        await session.commit()
    except Exception as e:
        logger.warning(f"Could not persist broadcast progress: {e}")


async def run_broadcast_worker(
    text_content: str,
    image_url: Optional[str] = None,
    button_text: Optional[str] = None,
    button_url: Optional[str] = None,
    target_filter: Optional[str] = "all"
):
    """Asynchronous background worker to broadcast to Telegram users in safe chunks with rate-limiting."""
    from app.bot.bot import bot
    from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

    if not bot:
        logger.warning("Broadcast worker aborted: BOT_TOKEN is not configured or bot instance is None.")
        return

    reply_markup = None
    if button_text and button_url:
        reply_markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text=button_text, url=button_url)]
        ])

    async with AsyncSessionLocal() as session:
        # Build query based on target_filter
        query = select(User.telegram_id)
        if target_filter == "active_today":
            yesterday = datetime.utcnow() - timedelta(days=1)
            query = query.where(User.is_banned == False, User.updated_at >= yesterday)
        elif target_filter == "verified_pubg":
            query = query.where(User.is_banned == False, User.pubg_id.isnot(None), User.in_game_name.isnot(None))
        elif target_filter == "banned":
            query = query.where(User.is_banned == True)
        else:
            query = query.where(User.is_banned == False)

        res = await session.execute(query)
        telegram_ids = [tid for tid in res.scalars().all() if tid]
        total_recipients = len(telegram_ids)

        progress = {
            "status": "running",
            "target_filter": target_filter,
            "total": total_recipients,
            "sent": 0,
            "failed": 0,
            "started_at": datetime.utcnow().isoformat(),
            "completed_at": None
        }
        await _save_broadcast_progress(session, progress)

        success_count = 0
        fail_count = 0

        # Process in batches of 50 users to minimize memory usage and avoid connection stalls
        CHUNK_SIZE = 50
        for i in range(0, total_recipients, CHUNK_SIZE):
            chunk = telegram_ids[i:i + CHUNK_SIZE]
            for t_id in chunk:
                try:
                    if image_url:
                        await bot.send_photo(
                            chat_id=t_id,
                            photo=image_url,
                            caption=text_content,
                            reply_markup=reply_markup,
                            parse_mode="HTML"
                        )
                    else:
                        await bot.send_message(
                            chat_id=t_id,
                            text=text_content,
                            reply_markup=reply_markup,
                            parse_mode="HTML"
                        )
                    success_count += 1
                except Exception:
                    fail_count += 1

                # 40ms sleep to stay well within Telegram's 30 msg/sec broadcast limit
                await asyncio.sleep(0.04)

            # Persist intermediate progress every chunk
            progress["sent"] = success_count
            progress["failed"] = fail_count
            await _save_broadcast_progress(session, progress)

        # Mark finished
        progress["status"] = "completed"
        progress["sent"] = success_count
        progress["failed"] = fail_count
        progress["completed_at"] = datetime.utcnow().isoformat()
        await _save_broadcast_progress(session, progress)
        logger.info(f"Broadcast completed. Total: {total_recipients}, Sent: {success_count}, Failed: {fail_count}")


@router.get("/broadcast/status")
async def get_broadcast_status(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_broadcast"))
):
    """Get status and live progress of the latest Telegram broadcast."""
    stmt = select(SystemSetting).where(SystemSetting.key == "broadcast_progress")
    res = await db.execute(stmt)
    st = res.scalar_one_or_none()
    if not st or not st.value_json:
        return {
            "status": "idle",
            "total": 0,
            "sent": 0,
            "failed": 0,
            "started_at": None,
            "completed_at": None
        }
    try:
        return json.loads(st.value_json)
    except Exception:
        return {"status": "unknown"}


@router.post("/broadcast")
async def send_broadcast(
    data: BroadcastMessageRequest,
    background_tasks: BackgroundTasks,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_broadcast"))
):
    """Launch asynchronous broadcast mailing to players."""
    background_tasks.add_task(
        run_broadcast_worker,
        text_content=data.text,
        image_url=data.image_url,
        button_text=data.button_text,
        button_url=data.button_url,
        target_filter=data.target_filter
    )

    await log_admin_action(
        db,
        action="SEND_BROADCAST",
        target=f"Target: {data.target_filter}",
        details=f"Xabarnoma yuborish boshlandi. Matn uzunligi: {len(data.text)}",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=request.client.host if request.client else None
    )

    return {
        "status": "success",
        "message": "Xabarnoma yuborish fonga joylashtirildi va boshlandi."
    }


# --- 4. Mandatory Channel Subscription Management ---
@router.get("/channels")
async def get_mandatory_channels(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_bot"))
):
    """Retrieve current mandatory channel subscription configuration."""
    stmt = select(SystemSetting).where(SystemSetting.key == "mandatory_subscription")
    res = await db.execute(stmt)
    st = res.scalar_one_or_none()

    if not st or not st.value_json:
        config = mandatory_sub_service.get_config()
    else:
        try:
            config = json.loads(st.value_json)
        except Exception:
            config = mandatory_sub_service.get_config()

    return {
        "is_enabled": bool(config.get("is_enabled", False)),
        "instruction_text_uz": config.get("instruction_text_uz") or "",
        "instruction_text_ru": config.get("instruction_text_ru") or "",
        "instruction_text_en": config.get("instruction_text_en") or "",
        "not_joined_alert_uz": config.get("not_joined_alert_uz") or "",
        "not_joined_alert_ru": config.get("not_joined_alert_ru") or "",
        "not_joined_alert_en": config.get("not_joined_alert_en") or "",
        "waiting_timer_seconds": int(config.get("waiting_timer_seconds") or 10),
        "waiting_alert_uz": config.get("waiting_alert_uz") or "",
        "waiting_alert_ru": config.get("waiting_alert_ru") or "",
        "waiting_alert_en": config.get("waiting_alert_en") or "",
        "channels": list(config.get("channels", []))
    }


@router.put("/channels")
async def update_mandatory_channels(
    data: MandatorySubscriptionUpdateRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_bot"))
):
    """Update mandatory channel subscription settings, persist to DB and update live bot cache."""
    raw_dict = data.model_dump()
    mandatory_sub_service.set_config(raw_dict)
    sanitized_config = mandatory_sub_service.get_config()

    # Pre-resolve and persist numeric IDs for channels so user lookups run 10x faster (220ms vs 2200ms)
    from app.bot.bot import bot
    from app.services.mandatory_subscription_service import extract_clean_chat_id
    if bot:
        for ch in sanitized_config.get("channels", []):
            if ch.get("channel_type") == "telegram":
                cid = ch.get("chat_id") or ch.get("url")
                if cid and not (str(cid).startswith("-") or str(cid).isdigit()):
                    try:
                        clean_tg = extract_clean_chat_id(cid)
                        target = int(clean_tg) if (clean_tg.startswith("-") or clean_tg.isdigit()) else clean_tg
                        chat_obj = await bot.get_chat(chat_id=target)
                        if chat_obj and chat_obj.id:
                            ch["chat_id"] = str(chat_obj.id)
                            mandatory_sub_service._numeric_id_cache[clean_tg] = int(chat_obj.id)
                    except Exception as ex:
                        logger.warning(f"Could not auto-resolve numeric chat_id for {cid}: {ex}")

    json_str = json.dumps(sanitized_config, ensure_ascii=False)

    stmt = select(SystemSetting).where(SystemSetting.key == "mandatory_subscription")
    res = await db.execute(stmt)
    st = res.scalar_one_or_none()

    if st:
        st.value_json = json_str
        st.updated_by = admin.username or str(admin.telegram_id)
    else:
        st = SystemSetting(
            key="mandatory_subscription",
            value_json=json_str,
            updated_by=admin.username or str(admin.telegram_id),
            description="Telegram bot mandatory channel subscription configuration"
        )
        db.add(st)

    await db.commit()

    await log_admin_action(
        db,
        action="UPDATE_MANDATORY_SUB",
        target="Telegram Mandatory Subscription",
        details=f"Holat: {'Yoqildi' if sanitized_config['is_enabled'] else 'Ochirildi'}, Kanallar soni: {len(sanitized_config['channels'])}",
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=request.client.host if request.client else None
    )

    return {
        "status": "success",
        "message": "Majburiy obuna sozlamalari muvaffaqiyatli saqlandi va botga qo'llandi!",
        "config": sanitized_config
    }


@router.post("/channels/test")
async def test_channel_connection(
    data: ChannelTestRequest,
    admin: AdminUser = Depends(require_permission("can_manage_bot"))
):
    """Admin diagnostic tool: test if a channel exists and whether the bot has administrator rights."""
    from app.bot.bot import bot

    chat_target = (data.chat_id or "").strip()
    if not chat_target and data.url:
        chat_target = data.url.strip()

    if not chat_target:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Kanal silkasi yoki chat_id kiritilishi shart!"
        )

    result = await mandatory_sub_service.test_single_channel(bot, chat_target)
    return result


# --- 5. Referral System & Proportional Math Engine Management ---
@router.get("/referrals")
async def get_admin_referral_settings(
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_referrals"))
):
    """Retrieve referral economy settings, live 3-mode preview, telemetry, and Top 20 referrers."""
    return await referral_service.get_admin_referral_dashboard(db)


@router.put("/referrals")
async def update_admin_referral_settings(
    data: ReferralSettingsSchema,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: AdminUser = Depends(require_permission("can_manage_referrals"))
):
    """Update referral economy settings, math mode, and share texts; audit-logged."""
    await referral_service.save_settings(
        db,
        data.model_dump(),
        updated_by=admin.username or str(admin.telegram_id)
    )
    await log_admin_action(
        db,
        action="UPDATE_REFERRAL_SETTINGS",
        target="Referral System",
        details=(
            f"Holat: {'Yoqildi' if data.is_enabled else 'Ochirildi'}, "
            f"Rejim: {data.math_mode}, "
            f"Bazaviy: {data.base_reward_coins} FXC / {data.base_reward_spins} Spin"
        ),
        admin_id=admin.id,
        admin_name=admin.full_name or admin.username,
        ip_address=request.client.host if request.client else None
    )
    dashboard = await referral_service.get_admin_referral_dashboard(db)
    return {
        "status": "success",
        "message": "Referal tizimi sozlamalari saqlandi va darhol qo'llandi!",
        **dashboard,
    }


@router.post("/referrals/preview")
async def preview_referral_math_modes(
    data: ReferralSettingsSchema,
    admin: AdminUser = Depends(require_permission("can_manage_referrals"))
):
    """Calculate live proportional rewards across all 3 math modes without saving."""
    return {
        "status": "success",
        "modes_preview": referral_service.generate_all_modes_preview(
            base_coins=data.base_reward_coins,
            base_spins=data.base_reward_spins,
            milestones=data.milestones,
        ),
    }

