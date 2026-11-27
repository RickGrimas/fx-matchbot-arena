import asyncio
import base64
import json
import logging
import re
from typing import Optional, Tuple
import httpx
from app.core.config import settings

logger = logging.getLogger(__name__)

# Concurrency control: max 10 simultaneous vision analyses to prevent OpenAI rate-limiting (429)
_VISION_SEMAPHORE = asyncio.Semaphore(10)

TASK_VISION_SYSTEM_PROMPT = """
You are an expert Anti-Fraud Vision Inspector for PUBG Mobile Apex Vanguard eSports gaming platform.
Your task is to analyze user-uploaded mobile screenshots to verify if the user has completed a social media mission ({task_type}: {action_type}).

TARGET PARAMETERS:
- Target Account / Post Owner: "{target_identifier}"
- Required Action: "{action_type}" (Expected: {action_instruction})

CRITICAL VERIFICATION RULES:
1. Target Identifier Check: Look for the target account handle/username "{target_identifier}". It must be visible on the profile header, top bar, post header, video caption, or author bio. Small case differences, '@' prefix, and minor punctuation variations (like leading dots, underscores, or prefixes, e.g. "._yozaax" vs "yozaax") are completely acceptable.
2. Action Verification:
   - If Required Action is "post_like": Check if the post belongs to "{target_identifier}" and the heart/like button is actively FILLED (red or solid white filled heart). If unliked/empty outline, is_verified=false.
   - If Required Action is "account_follow": The follow button must show "Following", "Requested", "Подписки", "Вы подписаны", "Obuna bo'lingan" or an active friend/subscription checkmark. If it says "Follow", "Follow back", "Подписаться", is_verified=false.
3. Anti-Fraud & Legitimacy:
   - The screenshot must be an authentic mobile screen of Instagram, TikTok, or YouTube (showing Subscribed / Obuna bo'lingan / Подписаться or Like).
   - Reject fake, completely black/white, unrelated memes, or game screenshots.

Return STRICT JSON only, matching this structure:
{
  "is_verified": true | false,
  "detected_platform": "instagram" | "tiktok" | "youtube" | "other",
  "detected_username": "extracted_name",
  "action_detected": "following" | "liked" | "not_followed" | "unliked" | "unknown",
  "confidence_score": 0.0 - 1.0,
  "explanation": "Clear explanation in Uzbek why it was approved or rejected"
}
"""


class AITaskVerifier:
    def __init__(self):
        self.api_key = settings.OPENAI_API_KEY
        self.model = "gpt-4o-mini" # High speed, cost effective, 128k context, vision capable

    async def verify_social_screenshot(
        self,
        image_bytes: bytes,
        target_identifier: str,
        task_type: str = "instagram",
        action_type: str = "account_follow",
        language: str = "uz",
        custom_prompt_addon: Optional[str] = None
    ) -> Tuple[bool, str, dict]:
        """
        Analyzes a screenshot via OpenAI GPT-4o-mini Vision to verify social media engagement.
        Dynamically adapts prompt to target identifier and action type (follow vs like).
        Guarded with asyncio.Semaphore to prevent rate limits during viral surges.
        """
        if not self.api_key:
            logger.error("OpenAI API key sozlanmagan!")
            return False, "AI tekshiruv xizmati vaqtincha faol emas.", {}

        # Encode image to base64
        base64_image = base64.b64encode(image_bytes).decode("utf-8")
        data_uri = f"data:image/jpeg;base64,{base64_image}"

        action_instruction = "Postga like bosilgan bo'lishi kerak" if action_type == "post_like" else "Akkauntga obuna bo'lingan (Following) bo'lishi kerak"

        system_prompt = (
            TASK_VISION_SYSTEM_PROMPT
            .replace("{target_identifier}", target_identifier)
            .replace("{task_type}", task_type)
            .replace("{action_type}", action_type)
            .replace("{action_instruction}", action_instruction)
        )
        if custom_prompt_addon and custom_prompt_addon.strip():
            # If admin configured custom guidelines for task vision, include them
            cleaned_addon = custom_prompt_addon.strip()
            if "match" not in cleaned_addon.lower() and "duel" not in cleaned_addon.lower():
                system_prompt += f"\n\nQo'shimcha Admin Qoidalari:\n{cleaned_addon}"

        user_prompt_text = (
            f"Platforma: {task_type}. Maqsadli nishon: {target_identifier}. Talab qilingan amal: {action_type} ({action_instruction}). "
            f"Iltimos, skrinshotni tahlil qilib, foydalanuvchi aynan shu talabni to'g'ri bajarganini tekshir va JSON formatda javob ber."
        )

        payload = {
            "model": self.model,
            "response_format": {"type": "json_object"},
            "messages": [
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": user_prompt_text
                        },
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": data_uri,
                                "detail": "low" # 'low' detail is 85 tokens (~$0.00015/image) and ultra fast!
                            }
                        }
                    ]
                }
            ],
            "max_tokens": 400,
            "temperature": 0.1
        }

        async with _VISION_SEMAPHORE:
            try:
                async with httpx.AsyncClient(timeout=30.0) as client:
                    response = await client.post(
                        "https://api.openai.com/v1/chat/completions",
                        headers={
                            "Authorization": f"Bearer {self.api_key}",
                            "Content-Type": "application/json"
                        },
                        json=payload
                    )

                    if response.status_code != 200:
                        logger.error(f"OpenAI Vision API xatolik: {response.status_code} - {response.text}")
                        return False, f"AI tekshiruvida xatolik yuz berdi ({response.status_code}). Iltimos qayta urinib ko'ring.", {}

                    data = response.json()
                    content_str = data["choices"][0]["message"]["content"]
                    result_json = json.loads(content_str)

                    is_verified = result_json.get("is_verified", False)
                    explanation = result_json.get("explanation", "Tekshiruv yakunlandi.")

                    return is_verified, explanation, result_json

            except httpx.TimeoutException:
                logger.error("OpenAI Vision timeout!")
                return False, "AI javob berish vaqti tugadi (Timeout). Iltimos, qayta urinib ko'ring.", {}
            except Exception as e:
                logger.error(f"Vision tahlilda kutilmagan xatolik: {e}")
                return False, f"Tahlil jarayonida xatolik yuz berdi: {str(e)}", {}


ai_task_verifier = AITaskVerifier()
