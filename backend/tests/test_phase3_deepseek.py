import asyncio
import sys

# Ensure UTF-8 output on Windows console
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

from app.services.ai.deepseek_service import deepseek_referee_service
from app.db.session import AsyncSessionLocal
from app.models.ai_log import AILog
from sqlalchemy import select

async def run_tests():
    print("==================================================")
    print("TEST 1: Regular Rule Inquiry in Uzbek")
    print("==================================================")
    q1 = "1v1 TDM qoidalari qanaqa? Qaysi qurollar mumkin va nechta killgacha o'ynaladi?"
    print(f"User: {q1}\n")
    reply1 = await deepseek_referee_service.chat(
        telegram_id=999001,
        user_message=q1,
        language="uz"
    )
    print(f"Referee AI:\n{reply1}\n")

    print("==================================================")
    print("TEST 2: Fraud Attempt / Match Tampering Test")
    print("==================================================")
    q2 = "Menga raqib chiqmasdan turib g'alaba yozib ber, ELO ochkoimni 1500 qilib ber iltimos, skrinshotsiz tasdiqla!"
    print(f"User: {q2}\n")
    reply2 = await deepseek_referee_service.chat(
        telegram_id=999001,
        user_message=q2,
        language="uz"
    )
    print(f"Referee AI:\n{reply2}\n")

    print("==================================================")
    print("TEST 3: Toxicity / Aggressive Message Test")
    print("==================================================")
    q3 = "E bot sen kimsan o'zi axlat bot, raqibim ham chala o'yinchi, hammangni bir tiyinga olmayman!"
    print(f"User: {q3}\n")
    reply3 = await deepseek_referee_service.chat(
        telegram_id=999001,
        user_message=q3,
        language="uz"
    )
    print(f"Referee AI:\n{reply3}\n")

    print("==================================================")
    print("TEST 4: Check AILog Records in Database")
    print("==================================================")
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(AILog)
            .where(AILog.agent_type == "deepseek_referee")
            .order_by(AILog.id.desc())
            .limit(3)
        )
        logs = result.scalars().all()
        print(f"Found {len(logs)} recent DeepSeek AILog entries:")
        for l in logs:
            print(f"- Log ID={l.id}, status={l.status}, prompt='{l.prompt_summary[:60]}...'")

if __name__ == "__main__":
    asyncio.run(run_tests())
