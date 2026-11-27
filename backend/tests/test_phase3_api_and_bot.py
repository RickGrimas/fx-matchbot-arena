import asyncio
import os
import sys
import httpx

sys.path.insert(0, os.path.abspath("."))

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

from fastapi.testclient import TestClient
from app.main import app
from app.bot.bot import dp, bot
from app.bot.handlers.ai_assistant import (
    AiAssistantStates,
    AI_BUTTON_TEXTS,
    WELCOME_MESSAGES
)
from app.bot.keyboards import is_exit_ai_button


def test_fastapi_endpoints():
    print("==================================================")
    print("API TEST: FastAPI Endpoints Verification")
    print("==================================================")
    client = TestClient(app)

    # 1. Test OpenAPI schema includes AI endpoints
    resp = client.get("/api/v1/openapi.json")
    assert resp.status_code == 200
    paths = resp.json()["paths"]
    assert "/api/v1/ai/chat" in paths, "Missing /api/v1/ai/chat endpoint"
    assert "/api/v1/ai/verify-screenshot" in paths, "Missing /api/v1/ai/verify-screenshot endpoint"
    assert "/api/v1/ai/verify-screenshot-upload" in paths, "Missing upload endpoint"
    assert "/api/v1/ai/chat/clear-history" in paths, "Missing clear-history endpoint"
    print("✓ All 4 AI endpoints registered in OpenAPI specification")

    # 2. Test /api/v1/ai/chat endpoint with quick query
    chat_payload = {
        "telegram_id": 999002,
        "message": "Assalomu alaykum hakam, qaysi xaritada o'ynaymiz?",
        "language": "uz"
    }
    chat_resp = client.post("/api/v1/ai/chat", json=chat_payload)
    assert chat_resp.status_code == 200, f"Chat API returned {chat_resp.status_code}: {chat_resp.text}"
    chat_data = chat_resp.json()
    assert chat_data["status"] == "success"
    assert chat_data["agent"] == "deepseek_referee"
    assert len(chat_data["response"]) > 20
    print("✓ POST /api/v1/ai/chat executed successfully")
    print(f"  AI Reply Snippet: {chat_data['response'][:80]}...\n")

    # 3. Test clear history endpoint
    clear_resp = client.post("/api/v1/ai/chat/clear-history?telegram_id=999002")
    assert clear_resp.status_code == 200
    print("✓ POST /api/v1/ai/chat/clear-history executed successfully\n")


def test_bot_ai_flow():
    print("==================================================")
    print("BOT TEST: Telegram Aiogram Router & Keyboards")
    print("==================================================")
    # Check that routers are properly registered
    router_names = [type(r).__name__ for r in dp.sub_routers]
    print(f"Registered Dispatcher Sub-routers: {len(dp.sub_routers)}")
    assert len(dp.sub_routers) >= 4, "Expected at least 4 routers in dispatcher"

    # Check exit buttons detection
    assert is_exit_ai_button("❌ Muloqotni yakunlash") == True
    assert is_exit_ai_button("⬅️ Ortga") == True
    assert is_exit_ai_button("/cancel") == True
    assert is_exit_ai_button("Salom hakam") == False
    print("✓ AI session exit buttons and triggers verified")

    # Check localized welcome messages exist
    for lang in ["uz", "ru", "en"]:
        assert lang in WELCOME_MESSAGES
        assert "Fx TDM" in WELCOME_MESSAGES[lang]
    print("✓ Localized referee welcome messages validated")


if __name__ == "__main__":
    test_fastapi_endpoints()
    test_bot_ai_flow()
    print("\n==================================================")
    print("ALL PHASE 3 INTEGRATION TESTS PASSED SUCCESSFULLY!")
    print("==================================================")
