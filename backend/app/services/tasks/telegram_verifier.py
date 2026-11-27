import logging
import re
from typing import Tuple
import httpx
from app.core.config import settings

logger = logging.getLogger(__name__)


def extract_telegram_chat_id(chat_identifier: str) -> str:
    """
    Extracts a clean Telegram chat identifier (@channel or -100xxxxxxx) from
    various formats:
      - 'https://t.me/futbol_zone24' -> '@futbol_zone24'
      - 'https://t.me/futbol_zone24/' -> '@futbol_zone24'
      - 't.me/futbol_zone24' -> '@futbol_zone24'
      - '@futbol_zone24' -> '@futbol_zone24'
      - 'futbol_zone24' -> '@futbol_zone24'
      - '-100123456789' -> '-100123456789'
    """
    if not chat_identifier:
        return ""
    val = str(chat_identifier).strip()

    # If it's a numeric ID (e.g., -100123456789 or 123456789)
    if val.startswith("-") or val.isdigit():
        return val

    # Strip query params, hashes and trailing slashes
    val = val.split("?")[0].split("#")[0].strip().rstrip("/")

    # Regex for t.me or telegram.me URL
    match = re.search(r"(?:https?://)?(?:www\.)?(?:t|telegram)\.me/([^/]+)", val, flags=re.IGNORECASE)
    if match:
        channel_name = match.group(1).lstrip("@").strip()
        if not channel_name.startswith("+") and channel_name.lower() != "joinchat":
            return f"@{channel_name}"
        return channel_name

    clean = val.lstrip("@").strip()
    return f"@{clean}"


class TelegramTaskVerifier:
    def __init__(self):
        self.bot_token = settings.BOT_TOKEN

    async def verify_chat_membership(self, chat_identifier: str, telegram_id: int) -> Tuple[bool, str]:
        """
        Verifies if a user with telegram_id is a member of chat_identifier (channel or group).
        chat_identifier can be '@channel_username', full URL 'https://t.me/...', or integer ID (e.g. -100123456789).
        Valid statuses: 'creator', 'administrator', 'member'
        """
        if not self.bot_token:
            return False, "Bot token sozlanmagan"

        # Format chat_identifier (auto-extract @username or numeric ID)
        clean_chat = extract_telegram_chat_id(chat_identifier)
        if not clean_chat:
            return False, "Kanal identifikatori topilmadi"

        url = f"https://api.telegram.org/bot{self.bot_token}/getChatMember"
        params = {
            "chat_id": clean_chat,
            "user_id": telegram_id
        }

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(url, params=params)
                data = response.json()

                if not data.get("ok"):
                    error_desc = data.get("description", "Noma'lum xatolik")
                    logger.warning(f"Telegram getChatMember xatolik ({clean_chat}, {telegram_id}): {error_desc}")
                    if "chat not found" in error_desc.lower():
                        return False, "Kanal yoki guruh topilmadi. Bot kanalga qo'shilgan va admin ekanligini tekshiring."
                    if "user not found" in error_desc.lower() or "member list is inaccessible" in error_desc.lower():
                        return False, "Foydalanuvchi kanal a'zosi emas."
                    return False, f"Telegram tekshiruvida xatolik: {error_desc}"

                result = data.get("result", {})
                member_status = result.get("status", "")

                if member_status in ("creator", "administrator", "member"):
                    return True, "Kanal a'zoligi muvaffaqiyatli tasdiqlandi!"
                elif member_status in ("left", "kicked"):
                    return False, "Siz ushbu kanalga a'zo emassiz. Iltimos avval a'zo bo'ling."
                elif member_status == "restricted":
                    # Check if user is still a member although restricted
                    is_member = result.get("is_member", False)
                    if is_member:
                        return True, "Kanal a'zoligi tasdiqlandi."
                    return False, "Siz kanalda cheklangansiz va faol a'zo emassiz."
                else:
                    return False, f"A'zolik statusi nomuvofiq: {member_status}"

        except httpx.RequestError as exc:
            logger.error(f"Telegram API ulanish xatosi: {exc}")
            return False, "Telegram serveriga ulanishda xatolik yuz berdi. Birozdan so'ng qayta urinib ko'ring."


telegram_task_verifier = TelegramTaskVerifier()
