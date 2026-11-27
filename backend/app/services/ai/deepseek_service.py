import json
import logging
import httpx
from typing import List, Optional
from sqlalchemy import select

from app.core.config import settings
from app.services.ai.prompts import REFEREE_SUPERVISOR_SYSTEM_PROMPT, TACTICAL_COACH_SYSTEM_PROMPT
from app.db.session import AsyncSessionLocal
from app.models.ai_log import AILog
from app.models.system_setting import SystemSetting
from app.models.user import User

logger = logging.getLogger(__name__)

# In-memory recent conversation history cache per telegram_id (keeps last 6 messages)
_user_conversation_cache: dict[int, list[dict]] = {}


def _get_tactical_coach_fallback(user_message: str) -> str:
    msg = user_message.lower()
    if any(k in msg for k in ["m416", "spray", "recoil", "nishon", "otish", "otishma"]):
        return (
            "🎯 **M416 TDM 1v1 Spray & Recoil Nazorati:**\n\n"
            "1. **Komplektatsiya:** Kompensator + Tikka dastak (Vertical) + Taktik priklad.\n"
            "2. **Crosshair Headshot Level:** Nishonni doimo yerga emas, raqib kalla balandligiga qaratib yuring. Ilk 3-5 ta o'q boshga tegsa, raqib bir lahzada yiqiladi.\n"
            "3. **Giroscope kompensatsiyasi:** 3x skopda giroskopni 280-320%, Red Dot da 350-400% oralig'iga qo'yib, otish paytida telefonni sekin pastga egishni mashq qiling."
        )
    elif any(k in msg for k in ["gyro", "giroskop", "sens", "sezgirlik", "fps", "sozlama"]):
        return (
            "📱 **TDM uchun Optimal Sezgirlik & Gyro Sozlamalari:**\n\n"
            "1. **Grafika:** Grafika — 'Smooth' (Silliq), Kadrlar chastotasi — '90 FPS' yoki '120 FPS'. Anti-aliasing o'chirilgan (ping va qotishni kamaytiradi).\n"
            "2. **3-shaxs (3rd Person No Scope):** Giroskop — 350%–400%, Kamera ADS — 120%.\n"
            "3. **Red Dot / Golografik:** Giroskop — 320%–380%, ADS — 55%–65%.\n"
            "💡 *Maslahat:* Mashq xonasida 10 daqiqa botlarga spray qilib, sezgirlikni o'z barmog'ingiz harakatiga moslang."
        )
    elif any(k in msg for k in ["peek", "burchak", "warehouse", "ombor", "pre-fire", "prefire"]):
        return (
            "🏢 **Warehouse Burchaklari va Peeking Sirlari:**\n\n"
            "1. **Right-Peek Ustunligi:** PUBG Mobile da o'ng tomondan nishon olish (Right Peek) tananing faqat 20% qismini ko'rsatadi. Chap tomondan chiqish esa tananing 60% qismini ochiq qoldiradi.\n"
            "2. **Pre-Fire (Oldindan o'q uzish):** Raqib qaysi konteyner yoki burchak orqasida turganini taxmin qilib, burchakdan chiqishdan 0.1 soniya oldin o'q uzishni boshlang.\n"
            "3. **Jiggle Peek:** Burchakda turib tez-tez chap va o'ngga siljish orqali dushmanning o'q sarflashiga majbur qiling va qayta o'qlash paytida hujum qiling."
        )
    elif any(k in msg for k in ["crouch", "drop", "dropshot", "yotish", "o'tirish", "slayd", "slide"]):
        return (
            "⚡ **Crouch & Drop-shot Yaqin Jang Taktikasi:**\n\n"
            "1. **Drop-shot vaqti:** Drop-shotni o'yin boshida emas, raqib sizga to'g'ridan-to'g'ri yaqinlashib o'q yog'dirayotgan lahzada qo'llang. Raqib nishoni avtomatik tarzda bo'shliqqa ketadi.\n"
            "2. **Crouch-spam (O'tirib-turish):** O'tirganda M416 sochilish radiusi (hip-fire spread) 25% ga kamayadi va o'qlar nishonga aniqroq tegadi.\n"
            "3. **Ehtiyot bo'ling:** Drop-shot paytida agar raqib boshga emas, oyoqqa otayotgan bo'lsa, boshingiz raqib nishoniga to'g'ri kelib qolishi mumkin. Shuning uchun buni kutilmaganda amalga oshiring."
        )
    elif any(k in msg for k in ["karta", "kartalar", "card", "gold", "kolleksiya", "yutuq", "uc olish", "uc ber"]):
        return (
            "🃏 **FX ARENA Kartalar Tizimi va Yutuqlar:**\n\n"
            "Tizimda **faqat Gold karta sizga yutuq olib keladi**!\n\n"
            "Qolgan barcha kartalarni esa **KOLLEKSIYA** sifatida yig'ing. "
            "Vaqti kelganda ajoyib yangiliklar sizni kutmoqda! 🚀\n\n"
            "💡 *Eslatma:* UC vaucherlari esa faqat Omad barabanida yutilishi mumkin."
        )
    return (
        "🎯 **Taktik Kouch Maslahati:**\n\n"
        "TDM 1v1 da g'alabaning 70% i — to'g'ri nishon joylashuvi (Crosshair placement) va tinch psixologiyaga bog'liq.\n"
        "• Dushman chiqishini kutganda nishonni doimo kalla balandligida ushlang.\n"
        "• Harakat paytida qisqa qadamlar (Jiggle) tashlang va doimo yaqin konteyner panasida bo'ling.\n"
        "Savolingizni aniqroq bering: Masalan, M416 spray, giroskop sozlamasi yoki Warehouse burchaklari haqida so'rang!"
    )


class DeepSeekRefereeService:
    def __init__(self):
        self.api_key = settings.DEEPSEEK_API_KEY
        self.base_url = settings.DEEPSEEK_BASE_URL.rstrip("/")
        self.model = settings.DEEPSEEK_MODEL

    async def _get_user_context(self, telegram_id: int) -> tuple[Optional[int], str]:
        """Fetch user profile from DB to inject relevant context for referee AI."""
        async with AsyncSessionLocal() as session:
            result = await session.execute(
                select(User).where(User.telegram_id == telegram_id)
            )
            user = result.scalar_one_or_none()

            if user:
                context = (
                    f"\n[ISHTIROKCHI PROFILI: Telegram ID={user.telegram_id}, "
                    f"PUBG ID={user.pubg_id or 'Kiritilmagan'}, "
                    f"Nik={user.in_game_name or 'Noma`lum'}, "
                    f"Tangalar={getattr(user, 'coins', 0)} FXC, "
                    f"BonusSpinlar={getattr(user, 'bonus_spins', 0)}, "
                    f"Qurilma={user.device or 'Noma`lum'}, "
                    f"Server={user.server or 'Global'}]"
                )
                return user.id, context
            return None, f"\n[ISHTIROKCHI PROFILI: Telegram ID={telegram_id} (Ro'yxatdan o'tmagan)]"

    async def chat(
        self,
        telegram_id: int,
        user_message: str,
        language: str = "uz",
        mode: str = "referee",
        custom_history: Optional[List[dict]] = None
    ) -> str:
        """
        Send message to DeepSeek Chat with Chief Referee or Tactical Coach persona.
        Logs interaction in DB and maintains short-term conversation context.
        """
        if not self.api_key or self.api_key == "your_deepseek_api_key":
            logger.error("DEEPSEEK_API_KEY is not configured.")
            if mode == "coach":
                return _get_tactical_coach_fallback(user_message)
            return (
                "⚠️ Hakam AI tizimi vaqtincha faol emas. Iltimos, keyinroq urinib ko'ring "
                "yoki administratorga murojaat qiling."
            )

        db_user_id, user_context = await self._get_user_context(telegram_id)

        # Determine prompt and parameters based on mode
        if mode == "coach":
            base_prompt = TACTICAL_COACH_SYSTEM_PROMPT
            temperature = 0.5
            max_tokens = 500
        else:
            base_prompt = REFEREE_SUPERVISOR_SYSTEM_PROMPT
            temperature = 0.3
            max_tokens = 1000

            # For referee mode, check admin custom prompt in SystemSetting
            try:
                async with AsyncSessionLocal() as session:
                    stmt = select(SystemSetting).where(SystemSetting.key == "ai_settings")
                    res = await session.execute(stmt)
                    st = res.scalar_one_or_none()
                    if st and st.value_json:
                        ai_settings = json.loads(st.value_json)
                        if ai_settings.get("deepseek_enabled") is False:
                            return "⚠️ Hakam AI tizimi administrator tomonidan vaqtincha o'chirilgan."

                        p_mode = ai_settings.get("deepseek_prompt_mode", "text")
                        file_content = ai_settings.get("deepseek_file_content")
                        text_prompt = ai_settings.get("deepseek_prompt_text")

                        if p_mode == "file" and file_content and file_content.strip():
                            base_prompt = file_content.strip()
                        elif text_prompt and text_prompt.strip():
                            base_prompt = text_prompt.strip()
            except Exception as err:
                logger.error(f"Failed to fetch ai_settings in deepseek service: {err}")

        # Build messages payload
        system_content = base_prompt + user_context
        messages = [{"role": "system", "content": system_content}]

        # Add conversation history
        history_key = f"{telegram_id}_{mode}"
        if custom_history is not None:
            messages.extend(custom_history)
        else:
            cached_history = _user_conversation_cache.get(history_key, [])
            messages.extend(cached_history)

        messages.append({"role": "user", "content": user_message})

        response_text = ""
        status = "success"

        try:
            async with httpx.AsyncClient(timeout=25.0) as client:
                res = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers={
                        "Authorization": f"Bearer {self.api_key}",
                        "Content-Type": "application/json"
                    },
                    json={
                        "model": self.model,
                        "messages": messages,
                        "temperature": temperature,
                        "max_tokens": max_tokens
                    }
                )

                if res.status_code != 200:
                    logger.error(f"DeepSeek API returned error {res.status_code}: {res.text}")
                    status = f"error_{res.status_code}"
                    if mode == "coach":
                        response_text = _get_tactical_coach_fallback(user_message)
                    else:
                        response_text = (
                            "⚠️ Hakam AI bilan ulanishda xatolik yuz berdi. "
                            "Iltimos, bir necha daqiqadan so'ng qayta urinib ko'ring."
                        )
                else:
                    data = res.json()
                    response_text = data["choices"][0]["message"]["content"].strip()

                    # Update history cache (keep last 6 turns)
                    if custom_history is None:
                        current_hist = _user_conversation_cache.setdefault(history_key, [])
                        current_hist.append({"role": "user", "content": user_message})
                        current_hist.append({"role": "assistant", "content": response_text})
                        if len(current_hist) > 6:
                            _user_conversation_cache[history_key] = current_hist[-6:]

        except Exception as e:
            logger.exception(f"DeepSeek service exception: {e}")
            status = "failed"
            if mode == "coach":
                response_text = _get_tactical_coach_fallback(user_message)
            else:
                response_text = (
                    "⚠️ Hakam AI bilan aloqa uzildi. Iltimos, internet aloqasini tekshiring "
                    "yoki botni qayta ishga tushiring."
                )

        # Record AI interaction log in database
        try:
            async with AsyncSessionLocal() as session:
                log_entry = AILog(
                    user_id=db_user_id,
                    match_id=None,
                    agent_type=f"deepseek_{mode}",
                    prompt_summary=user_message[:500],
                    response_summary=response_text[:500],
                    status=status
                )
                session.add(log_entry)
                await session.commit()
        except Exception as log_err:
            logger.error(f"Failed to save DeepSeek AILog: {log_err}")

        return response_text

    def clear_history(self, telegram_id: int):
        """Reset conversation memory for a user."""
        for key in [telegram_id, f"{telegram_id}_referee", f"{telegram_id}_coach"]:
            if key in _user_conversation_cache:
                del _user_conversation_cache[key]


deepseek_referee_service = DeepSeekRefereeService()
