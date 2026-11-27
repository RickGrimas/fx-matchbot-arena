import logging
import json
import httpx
from datetime import datetime, timezone
from typing import List, Optional, Dict, Any
from sqlalchemy import select, func, or_, String
from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.models.admin_user import AdminUser
from app.models.system_setting import SystemSetting

logger = logging.getLogger(__name__)

SUPERADMIN_AI_SYSTEM_PROMPT = """
Siz — FX ARENA (PUBG Mobile Gamifikatsiyalashgan TMA Ekosistemasi)ning Bosh Operatori va Super Administrator Yordamchisisiz (AI Executive Assistant).
Sizning vazifangiz Bosh Administratorga tizimni Telegram chat orqali boshqarishda yordam berish:
1. Tizim telemetriyasini, foydalanuvchilar soni, FX Coins iqtisodiyoti va o'yinchilar statistikasini tahlil qilish va hisobot berish.
2. O'yinchilarni qidirish, ularning tanga balansi (coins), energiyasi, bonus spinlari va referral statistikasini ko'rsatish.
3. Agar administrator o'yinchiga tanga berish/ayirishni, bonus spin qo'shishni yoki ban qilishni so'rasa, tegishli funksiyani chaqiring.
   Siz to'g'ridan-to'g'ri o'zgartira olmaysiz — tizim avtomatik ravishda administratordan yakuniy tasdiq so'raydi.

Javoblaringiz aniq, taktik va professional kiber-boshqaruv uslubida bo'lsin. O'zbek tilida (yoki admin yozgan tilda) javob bering.
"""

SUPERADMIN_TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "get_system_stats",
            "description": "Tizimning jami foydalanuvchilari, bloklanganlar soni va umumiy iqtisodiyot telemetriyasini olish",
            "parameters": {
                "type": "object",
                "properties": {},
                "required": []
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "search_player",
            "description": "O'yinchini PUBG ID, nikneym yoki Telegram ID bo'yicha qidirib, uning tangalar, energiya va spin telemetriyasini olish",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "PUBG ID, nikneym yoki Telegram ID"}
                },
                "required": ["query"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "propose_ban_player",
            "description": "O'yinchini qoidabuzarlik yoki firibgarlik uchun ban qilish taklifini tayyorlash",
            "parameters": {
                "type": "object",
                "properties": {
                    "player_pubg_id": {"type": "string", "description": "Ban qilinadigan o'yinchining PUBG ID yoki ID raqami"},
                    "reason": {"type": "string", "description": "Ban qilish sababi"}
                },
                "required": ["player_pubg_id", "reason"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "propose_adjust_coins",
            "description": "O'yinchiga FX tanga qo'shish yoki jarima sifatida tanga ayirish taklifini tayyorlash",
            "parameters": {
                "type": "object",
                "properties": {
                    "player_pubg_id": {"type": "string", "description": "O'yinchining PUBG ID yoki ID raqami"},
                    "delta": {"type": "number", "description": "Qo'shiladigan yoki ayiriladigan tanga miqdori (masalan -500 yoki +1000)"},
                    "reason": {"type": "string", "description": "Sababi"}
                },
                "required": ["player_pubg_id", "delta", "reason"]
            }
        }
    },
    {
        "type": "function",
        "function": {
            "name": "propose_add_spins",
            "description": "O'yinchiga Omad Barabani uchun bonus spinlar qo'shish taklifini tayyorlash",
            "parameters": {
                "type": "object",
                "properties": {
                    "player_pubg_id": {"type": "string", "description": "O'yinchining PUBG ID yoki ID raqami"},
                    "spins": {"type": "integer", "description": "Qo'shiladigan bonus spinlar soni (masalan 1, 3, 5)"},
                    "reason": {"type": "string", "description": "Sababi"}
                },
                "required": ["player_pubg_id", "spins", "reason"]
            }
        }
    }
]


class DeepSeekSuperAdminService:
    def __init__(self):
        self.api_key = settings.DEEPSEEK_API_KEY
        self.base_url = settings.DEEPSEEK_BASE_URL.rstrip("/")
        self.model = settings.DEEPSEEK_MODEL

    async def execute_tool_call(self, tool_name: str, arguments: dict) -> tuple[str, Optional[dict]]:
        """Execute tool and return (result_text, pending_confirmation_action)."""
        async with AsyncSessionLocal() as session:
            if tool_name == "get_system_stats":
                u_count = await session.scalar(select(func.count(User.id))) or 0
                banned_count = await session.scalar(select(func.count(User.id)).where(User.is_banned == True)) or 0
                total_coins = await session.scalar(select(func.sum(User.coins))) or 0
                admins_count = await session.scalar(select(func.count(AdminUser.id)).where(AdminUser.is_active == True)) or 0
                return json.dumps({
                    "total_registered_users": u_count,
                    "banned_users": banned_count,
                    "total_system_coins_held": total_coins,
                    "active_admin_moderators": admins_count
                }), None

            elif tool_name == "search_player":
                query_str = arguments.get("query", "").strip()
                stmt = select(User).where(
                    or_(
                        User.pubg_id.ilike(f"%{query_str}%"),
                        User.in_game_name.ilike(f"%{query_str}%"),
                        User.username.ilike(f"%{query_str}%")
                    )
                )
                res = await session.execute(stmt)
                user = res.scalars().first()
                if not user:
                    return json.dumps({"status": "not_found", "message": f"'{query_str}' bo'yicha o'yinchi topilmadi"}), None
                return json.dumps({
                    "id": user.id,
                    "pubg_id": user.pubg_id,
                    "in_game_name": user.in_game_name,
                    "telegram_id": user.telegram_id,
                    "coins": user.coins,
                    "energy": user.energy,
                    "bonus_spins": user.bonus_spins,
                    "daily_taps": user.daily_taps_count,
                    "referrals": user.referrals_count,
                    "is_banned": user.is_banned
                }), None

            elif tool_name == "propose_ban_player":
                pid = str(arguments.get("player_pubg_id", "")).strip()
                reason = arguments.get("reason", "Qoidabuzarlik")
                stmt = select(User).where(or_(User.pubg_id == pid, func.cast(User.id, String) == pid))
                res = await session.execute(stmt)
                user = res.scalars().first()
                if not user:
                    return json.dumps({"status": "error", "message": f"O'yinchi topilmadi: {pid}"}), None
                
                action_spec = {
                    "action_type": "ban",
                    "user_id": user.id,
                    "pubg_id": user.pubg_id or str(user.id),
                    "name": user.in_game_name or f"User #{user.id}",
                    "reason": reason
                }
                return json.dumps({"status": "requires_confirmation", "action": action_spec}), action_spec

            elif tool_name in ["propose_adjust_coins", "propose_adjust_elo"]:
                pid = str(arguments.get("player_pubg_id", "")).strip()
                delta = int(arguments.get("delta", 0))
                reason = arguments.get("reason", "Admin qarori")
                stmt = select(User).where(or_(User.pubg_id == pid, func.cast(User.id, String) == pid))
                res = await session.execute(stmt)
                user = res.scalars().first()
                if not user:
                    return json.dumps({"status": "error", "message": f"O'yinchi topilmadi: {pid}"}), None

                action_spec = {
                    "action_type": "adjust_coins",
                    "user_id": user.id,
                    "pubg_id": user.pubg_id or str(user.id),
                    "name": user.in_game_name or f"User #{user.id}",
                    "delta": delta,
                    "reason": reason
                }
                return json.dumps({"status": "requires_confirmation", "action": action_spec}), action_spec

            elif tool_name == "propose_add_spins":
                pid = str(arguments.get("player_pubg_id", "")).strip()
                spins = int(arguments.get("spins", 1))
                reason = arguments.get("reason", "Bonus spin mukofoti")
                stmt = select(User).where(or_(User.pubg_id == pid, func.cast(User.id, String) == pid))
                res = await session.execute(stmt)
                user = res.scalars().first()
                if not user:
                    return json.dumps({"status": "error", "message": f"O'yinchi topilmadi: {pid}"}), None

                action_spec = {
                    "action_type": "add_spins",
                    "user_id": user.id,
                    "pubg_id": user.pubg_id or str(user.id),
                    "name": user.in_game_name or f"User #{user.id}",
                    "delta": spins,
                    "reason": reason
                }
                return json.dumps({"status": "requires_confirmation", "action": action_spec}), action_spec

        return json.dumps({"status": "unknown_tool"}), None

    async def chat(self, user_message: str) -> tuple[str, Optional[dict]]:
        """
        Process Super Admin message using DeepSeek tool calling.
        Returns (response_text, pending_confirmation_action).
        """
        if not self.api_key or self.api_key == "your_deepseek_api_key":
            return ("⚠️ DeepSeek API kaliti ulanmagan.", None)

        messages = [
            {"role": "system", "content": SUPERADMIN_AI_SYSTEM_PROMPT},
            {"role": "user", "content": user_message}
        ]

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                resp = await client.post(
                    f"{self.base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                    json={
                        "model": self.model,
                        "messages": messages,
                        "tools": SUPERADMIN_TOOLS,
                        "tool_choice": "auto",
                        "temperature": 0.3
                    }
                )
                resp.raise_for_status()
                data = resp.json()
                choice = data["choices"][0]["message"]

                if choice.get("tool_calls"):
                    tool_call = choice["tool_calls"][0]
                    fn_name = tool_call["function"]["name"]
                    fn_args = json.loads(tool_call["function"]["arguments"])

                    tool_result_str, pending_action = await self.execute_tool_call(fn_name, fn_args)

                    if pending_action:
                        act_type = pending_action["action_type"]
                        action_labels = {
                            "ban": "FOYDALANUVCHINI BLOKLASH (BAN)",
                            "adjust_coins": "FX TANGA BALANSINI O'ZGARTIRISH",
                            "add_spins": "BONUS SPIN QO'SHISH"
                        }
                        label = action_labels.get(act_type, act_type.upper())

                        action_msg = (
                            f"⚠️ <b>Super Admin Boshqaruv Tasdig'i:</b>\n\n"
                            f"📌 <b>Amal:</b> {label}\n"
                            f"👤 <b>O'yinchi:</b> {pending_action['name']} (PUBG ID: {pending_action['pubg_id']})\n"
                            f"📝 <b>Sabab:</b> {pending_action['reason']}\n"
                        )
                        if act_type == "adjust_coins":
                            action_msg += f"🪙 <b>Tanga o'zgarishi:</b> {'+' if pending_action['delta'] > 0 else ''}{pending_action['delta']} FXC\n"
                        elif act_type == "add_spins":
                            action_msg += f"🎁 <b>Bonus spin:</b> +{pending_action['delta']} ta Spin\n"
                        action_msg += "\nUshbu amalni bajarishni tasdiqlaysizmi?"
                        return (action_msg, pending_action)

                    messages.append(choice)
                    messages.append({
                        "role": "tool",
                        "tool_call_id": tool_call["id"],
                        "content": tool_result_str
                    })

                    second_resp = await client.post(
                        f"{self.base_url}/chat/completions",
                        headers={"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"},
                        json={
                            "model": self.model,
                            "messages": messages,
                            "temperature": 0.3
                        }
                    )
                    second_resp.raise_for_status()
                    second_choice = second_resp.json()["choices"][0]["message"]
                    return (second_choice["content"], None)

                return (choice["content"], None)

        except Exception as e:
            logger.exception(f"DeepSeek SuperAdmin chat error: {e}")
            return (f"⚠️ AI xizmatida xatolik yuz berdi: {str(e)}", None)


deepseek_superadmin_service = DeepSeekSuperAdminService()
