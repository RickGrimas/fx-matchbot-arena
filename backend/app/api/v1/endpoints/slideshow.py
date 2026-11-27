import json
import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.system_setting import SystemSetting

logger = logging.getLogger("fxtdm.slideshow")

router = APIRouter()

DEFAULT_SLIDES = [
    {
        "id": "slide_1",
        "title": "3D Oltin Tanga & Daromad",
        "badge": "TAP-TO-EARN // 60 FPS",
        "reward_text": "KUNLIK 4,000 TAP",
        "description": "Aylanuvchi 3D tangani bosing, energiyangizni to'ldiring va hisobingizdagi balansni oshiring!",
        "image_url": "/images/radar_bg.jpg",
        "media_type": "image",
        "video_url": None,
        "video_duration": 8,
        "button_text": "TANGA BOSISH",
        "button_action": "tap",
        "badgeBg": "bg-amber-500 text-black font-black",
        "btnIcon": "toll",
        "btnClass": "bg-gradient-to-r from-amber-500 to-yellow-400 hover:from-amber-400 hover:to-yellow-300 text-slate-950 font-black shadow-[0_0_15px_rgba(251,191,36,0.6)]",
        "is_active": True,
        "order": 1
    },
    {
        "id": "slide_2",
        "title": "25-talik Maxfiy PUBG Kartalari",
        "badge": "GACHA // 25 CARDS",
        "reward_text": "50,000 FXC GRAN-PRI",
        "description": "5x5 Mystery Grid katakchalaridan 5-darajali noyob PUBG kartalarini oching va 50,000 FXC Gran-Pri yuting!",
        "image_url": "/images/slide_warehouse.jpg",
        "media_type": "image",
        "video_url": None,
        "video_duration": 8,
        "button_text": "KARTALARNI OCHISH",
        "button_action": "cards",
        "badgeBg": "bg-cyan-500 text-black font-black",
        "btnIcon": "grid_view",
        "btnClass": "cyber-btn-primary text-white shadow-[0_0_12px_rgba(56,189,248,0.4)]",
        "is_active": True,
        "order": 2
    },
    {
        "id": "slide_3",
        "title": "Taktik Missiyalar & Bepul Sovrinlar",
        "badge": "AI VERIFY // REWARDS",
        "reward_text": "+COINS & +SPINS",
        "description": "Ijtimoiy tarmoq vazifalarini bajaring, AI skrinshot tekshiruvi orqali bepul tanga va spinlarga ega bo'ling!",
        "image_url": "/images/slide_anticheat.jpg",
        "media_type": "image",
        "video_url": None,
        "video_duration": 8,
        "button_text": "MISSIYALARGA O'TISH",
        "button_action": "tasks",
        "badgeBg": "bg-emerald-500 text-black font-black",
        "btnIcon": "task_alt",
        "btnClass": "cyber-btn-primary text-white shadow-[0_0_12px_rgba(56,189,248,0.4)]",
        "is_active": True,
        "order": 3
    },
    {
        "id": "slide_4",
        "title": "Omad Barabani & Airdrop",
        "badge": "AIRDROP // HAR 24 SOAT",
        "reward_text": "KUNLIK BEPUL URINISH",
        "description": "G'ildirakni aylantiring, PUBG 60 UC, FX Coins va airdrop sandiqlarini yutib oling!",
        "image_url": "/images/radar_bg.jpg",
        "media_type": "image",
        "video_url": None,
        "video_duration": 8,
        "button_text": "BARABANNI AYLANTIRISH",
        "button_action": "wheel",
        "badgeBg": "bg-amber-500 text-black font-black",
        "btnIcon": "casino",
        "btnClass": "bg-gradient-to-r from-amber-500 to-yellow-400 hover:from-amber-400 hover:to-yellow-300 text-slate-950 font-black shadow-[0_0_15px_rgba(251,191,36,0.6)]",
        "is_active": True,
        "order": 4
    },
    {
        "id": "slide_5",
        "title": "FX Coins & Kartalar Reytingi",
        "badge": "LEADERBOARD // TOP-100",
        "reward_text": "TOP REYTING",
        "description": "Eng ko'p tanga to'plagan va 25 ta PUBG kartasini to'liq yig'gan o'yinchilar qatoriga qo'shiling!",
        "image_url": "/images/slide_tournament.jpg",
        "media_type": "image",
        "video_url": None,
        "video_duration": 8,
        "button_text": "REYTINGNI KO'RISH",
        "button_action": "ranks",
        "badgeBg": "bg-gradient-to-r from-emerald-500 to-cyan-500 text-slate-950 font-black",
        "btnIcon": "leaderboard",
        "btnClass": "bg-gradient-to-r from-emerald-500 to-cyan-500 hover:from-emerald-400 hover:to-cyan-400 text-slate-950 font-black shadow-[0_0_15px_rgba(0,255,157,0.4)]",
        "is_active": True,
        "order": 5
    }
]


@router.get("")
@router.get("/")
async def get_public_slideshow(
    include_all: bool = Query(False, description="Include inactive slides if true"),
    db: AsyncSession = Depends(get_db)
):
    """
    Public slideshow banners endpoint for TMA Player App and external clients.
    Returns currently active banners configured by Admin HQ.
    """
    try:
        stmt = select(SystemSetting).where(SystemSetting.key == "slideshow")
        res = await db.execute(stmt)
        setting = res.scalar_one_or_none()

        if not setting or not setting.value_json:
            return {"status": "success", "slides": DEFAULT_SLIDES}

        raw_slides = json.loads(setting.value_json)
        if not raw_slides:
            return {"status": "success", "slides": DEFAULT_SLIDES}

        processed_slides = []
        for s in raw_slides:
            is_active = s.get("is_active", True)
            if not include_all and not is_active:
                continue

            raw_btn_text = s.get("button_text") or "OCHISH"
            clean_btn_text = str(raw_btn_text).replace("➔", "").strip()

            processed_slides.append({
                "id": str(s.get("id", "")),
                "title": s.get("title", ""),
                "badge": s.get("badge", "FX ARENA"),
                "reward_text": s.get("reward_text", ""),
                "description": s.get("description", ""),
                "image_url": s.get("image_url") or "/images/radar_bg.jpg",
                "media_type": s.get("media_type") or ("video" if (s.get("video_url") or "").endswith((".mp4", ".webm", ".mov")) else "image"),
                "video_url": s.get("video_url"),
                "video_duration": int(s.get("video_duration") or 8),
                "button_text": clean_btn_text or "OCHISH",
                "button_action": s.get("button_action") or "tasks",
                "badgeBg": s.get("badgeBg"),
                "btnIcon": s.get("btnIcon"),
                "btnClass": s.get("btnClass"),
                "is_active": is_active,
                "order": int(s.get("order") or 0)
            })

        processed_slides.sort(key=lambda x: x["order"])
        return {"status": "success", "slides": processed_slides}

    except Exception as e:
        logger.error(f"Error loading public slideshow: {e}", exc_info=True)
        return {"status": "success", "slides": DEFAULT_SLIDES}


@router.get("/rules")
async def get_public_system_rules(db: AsyncSession = Depends(get_db)):
    """Public endpoint: get dynamic system rules and protocol."""
    stmt = select(SystemSetting).where(SystemSetting.key == "system_rules")
    res = await db.execute(stmt)
    setting = res.scalar_one_or_none()
    if not setting or not setting.value_json:
        return {"status": "success", "rules": {}}
    try:
        data = json.loads(setting.value_json)
        return {"status": "success", "rules": data}
    except Exception:
        return {"status": "success", "rules": {}}


@router.get("/system-status")
async def get_public_system_status(db: AsyncSession = Depends(get_db)):
    """Public endpoint: returns maintenance mode status and platform health."""
    m_stmt = select(SystemSetting.value_json).where(SystemSetting.key == "maintenance_mode")
    res = await db.execute(m_stmt)
    val = res.scalar_one_or_none()
    m_info = {"enabled": False, "reason": None}
    if val:
        try:
            parsed = json.loads(val) if isinstance(val, str) else val
            if isinstance(parsed, dict):
                m_info["enabled"] = bool(parsed.get("enabled"))
                m_info["reason"] = parsed.get("reason")
        except Exception:
            pass
    return {"status": "success", "maintenance": m_info}
