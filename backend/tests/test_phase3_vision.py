import asyncio
import io
import base64
import sys
from PIL import Image, ImageDraw, ImageFont

if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass

from app.services.ai.openai_vision_service import openai_vision_service
from app.db.session import AsyncSessionLocal
from app.models.match import Match
from app.models.user import User
from app.models.ai_log import AILog
from sqlalchemy import select


def create_sample_pubg_tdm_screenshot(verifier_code: str = "4921") -> str:
    """Generate a realistic mock PUBG Mobile TDM match end result image."""
    img = Image.new("RGB", (800, 450), color=(20, 25, 35))
    draw = ImageDraw.Draw(img)

    # Top banner: VICTORY / TDM SUMMARY
    draw.rectangle([0, 0, 800, 60], fill=(15, 20, 30))
    draw.text((320, 18), "TEAM DEATHMATCH - VICTORY", fill=(255, 215, 0))

    # Host Card (Blue Team - Winner)
    draw.rectangle([50, 100, 380, 320], fill=(25, 45, 75), outline=(0, 150, 255), width=2)
    draw.text((70, 120), "HOST: UzSniper99", fill=(255, 255, 255))
    draw.text((70, 160), "KILLS (Eliminations): 20", fill=(0, 255, 128))
    draw.text((70, 200), "Damage: 2450", fill=(200, 200, 200))
    draw.text((70, 240), "MVP - WINNER", fill=(255, 215, 0))

    # Guest Card (Red Team - Defeated)
    draw.rectangle([420, 100, 750, 320], fill=(75, 30, 35), outline=(255, 60, 60), width=2)
    draw.text((440, 120), "GUEST: ShadowKill", fill=(255, 255, 255))
    draw.text((440, 160), "KILLS (Eliminations): 14", fill=(255, 120, 120))
    draw.text((440, 200), "Damage: 1820", fill=(200, 200, 200))
    draw.text((440, 240), "DEFEATED", fill=(180, 180, 180))

    # In-game Chat Box with 4-digit Anti-Cheat Code
    draw.rectangle([50, 350, 750, 410], fill=(10, 12, 18), outline=(100, 100, 120), width=1)
    draw.text((65, 360), f"Game Chat [ALL] UzSniper99: Fx TDM Anti-Cheat Code: {verifier_code}", fill=(255, 255, 255))
    draw.text((65, 385), "Match Duration: 08:42 | Server: Europe | Mode: Warehouse 1v1", fill=(150, 150, 150))

    buffered = io.BytesIO()
    img.save(buffered, format="JPEG", quality=90)
    return base64.b64encode(buffered.getvalue()).decode("utf-8")


def create_non_pubg_image() -> str:
    """Generate a random non-PUBG image to test rejection/fraud handling."""
    img = Image.new("RGB", (400, 300), color=(200, 200, 200))
    draw = ImageDraw.Draw(img)
    draw.text((50, 140), "This is a random recipe photo, not PUBG.", fill=(0, 0, 0))
    buffered = io.BytesIO()
    img.save(buffered, format="JPEG")
    return base64.b64encode(buffered.getvalue()).decode("utf-8")


async def run_tests():
    print("==================================================")
    print("VISION TEST 1: Valid PUBG TDM Screenshot with Code")
    print("==================================================")

    # Ensure a match exists in DB
    async with AsyncSessionLocal() as session:
        # Check or create test users
        res_u1 = await session.execute(select(User).where(User.telegram_id == 888001))
        u1 = res_u1.scalar_one_or_none()
        if not u1:
            u1 = User(telegram_id=888001, username="uzsniper", in_game_name="UzSniper99", pubg_id="5123456789")
            session.add(u1)
            await session.commit()
            await session.refresh(u1)

        res_u2 = await session.execute(select(User).where(User.telegram_id == 888002))
        u2 = res_u2.scalar_one_or_none()
        if not u2:
            u2 = User(telegram_id=888002, username="shadowkill", in_game_name="ShadowKill", pubg_id="5987654321")
            session.add(u2)
            await session.commit()
            await session.refresh(u2)

        # Create test match
        test_match = Match(
            host_id=u1.id,
            guest_id=u2.id,
            status="verifying",
            verifier_code="4921"
        )
        session.add(test_match)
        await session.commit()
        await session.refresh(test_match)
        match_id = test_match.id
        print(f"Created test Match ID={match_id} with verifier_code='4921'")

    b64_image = create_sample_pubg_tdm_screenshot("4921")
    print("Sending screenshot to OpenAI GPT-4o Vision...")

    result1 = await openai_vision_service.verify_match_screenshot(
        match_id=match_id,
        image_base64=b64_image,
        expected_code="4921"
    )

    print(f"\nResult 1 Decision: {result1.decision}")
    print(f"Confidence: {result1.confidence_score}")
    print(f"Is PUBG Screenshot: {result1.is_pubg_screenshot}")
    print(f"Code Found: {result1.verifier_code_found} (Detected: '{result1.detected_verifier_code}')")
    print(f"Code Matches: {result1.code_matches}")
    print(f"Host: {result1.host_player.name} -> {result1.host_player.kills} kills")
    print(f"Guest: {result1.guest_player.name} -> {result1.guest_player.kills} kills")
    print(f"Winner: {result1.winner}")
    print(f"Reason: {result1.reason}\n")

    # Verify Match state in DB
    async with AsyncSessionLocal() as session:
        res_m = await session.execute(select(Match).where(Match.id == match_id))
        updated_match = res_m.scalar_one_or_none()
        print(f"Updated DB Match Status: {updated_match.status}")
        print(f"Scores: Host={updated_match.host_score}, Guest={updated_match.guest_score}")
        print(f"Winner ID: {updated_match.winner_id} (Host ID was {u1.id})")
        print(f"AI Verified: {updated_match.ai_verified}, Confidence: {updated_match.ai_confidence}")

    print("\n==================================================")
    print("VISION TEST 2: Invalid Non-PUBG Image")
    print("==================================================")
    invalid_b64 = create_non_pubg_image()
    result2 = await openai_vision_service.verify_match_screenshot(
        match_id=match_id,
        image_base64=invalid_b64,
        expected_code="4921"
    )
    print(f"Result 2 Decision: {result2.decision}")
    print(f"Is PUBG Screenshot: {result2.is_pubg_screenshot}")
    print(f"Reason: {result2.reason}")

if __name__ == "__main__":
    asyncio.run(run_tests())
