import asyncio
import io
from datetime import datetime, timedelta
from PIL import Image

from app.models.task import Task
from app.models.user_task import UserTask
from app.models.user import User
from app.services.tasks.image_hash_service import image_hash_service
from app.services.tasks.telegram_verifier import telegram_task_verifier
from app.services.tasks.ai_task_verifier import ai_task_verifier


def create_dummy_image(color=(255, 0, 0), size=(100, 100)) -> bytes:
    """Helper to generate in-memory dummy JPEG image bytes."""
    img = Image.new('RGB', size, color=color)
    buf = io.BytesIO()
    img.save(buf, format='JPEG')
    return buf.getvalue()


def test_image_hash_service():
    """Test SHA256 and dHash perceptual image hashing for duplicate detection."""
    img1 = create_dummy_image(color=(255, 0, 0))
    img2 = create_dummy_image(color=(255, 0, 0)) # Identical
    img3 = create_dummy_image(color=(0, 255, 0)) # Different

    hash1 = image_hash_service.calculate_sha256(img1)
    hash2 = image_hash_service.calculate_sha256(img2)
    hash3 = image_hash_service.calculate_sha256(img3)

    assert hash1 == hash2, "Identical images must yield identical SHA256 hash"
    assert hash1 != hash3, "Different images must yield different SHA256 hash"

    dhash1 = image_hash_service.calculate_dhash(img1)
    dhash2 = image_hash_service.calculate_dhash(img2)
    assert dhash1 == dhash2, "Identical images must yield identical dHash"

    dist_identical = image_hash_service.hamming_distance(dhash1, dhash2)
    assert dist_identical == 0, "Identical images must have 0 hamming distance"


def test_task_model_structure():
    """Verify Task and UserTask models have all required fields and defaults."""
    task = Task(
        title="Test Mission",
        task_type="telegram",
        action_type="channel_join",
        sponsor_name="Apex Sponsor",
        target_limit=1000,
        current_completions=0,
        status="active",
        is_auto_switch=True,
        queue_order=1,
        verification_method="telegram_bot",
        target_url="https://t.me/test_channel",
        target_identifier="@test_channel",
        reward_coins=500,
        reward_spin_tickets=1,
        is_active=True,
        timer_seconds=25,
        required_watch_seconds=30
    )

    assert task.title == "Test Mission"
    assert task.action_type == "channel_join"
    assert task.sponsor_name == "Apex Sponsor"
    assert task.target_limit == 1000
    assert task.current_completions == 0
    assert task.status == "active"
    assert task.is_auto_switch is True
    assert task.queue_order == 1
    assert task.reward_coins == 500
    assert task.reward_spin_tickets == 1
    assert task.is_active is True
    assert task.timer_seconds == 25
    assert task.required_watch_seconds == 30

    user_task = UserTask(
        user_id=1,
        task_id=1,
        status="in_progress",
        attempts_count=1,
        order_index=1,
        local_screenshot_path="static/uploads/tasks/task_1/proof_0001_12345.jpg",
        started_at=datetime.utcnow()
    )

    assert user_task.user_id == 1
    assert user_task.status == "in_progress"
    assert user_task.attempts_count == 1
    assert user_task.order_index == 1
    assert "proof_0001" in user_task.local_screenshot_path


async def test_ai_task_verifier_prompt_integrity():
    """Ensure AI Task Verifier system prompt contains key dynamic criteria."""
    from app.services.tasks.ai_task_verifier import TASK_VISION_SYSTEM_PROMPT
    assert "Anti-Fraud Vision Inspector" in TASK_VISION_SYSTEM_PROMPT
    assert "Target Identifier Check" in TASK_VISION_SYSTEM_PROMPT
    assert "Action Verification" in TASK_VISION_SYSTEM_PROMPT
    assert "post_like" in TASK_VISION_SYSTEM_PROMPT
    assert "account_follow" in TASK_VISION_SYSTEM_PROMPT
    assert "strict json only" in TASK_VISION_SYSTEM_PROMPT.lower()


def test_api_routes_registered():
    """Verify tasks, admin_tasks and secret_room routes are properly exposed in OpenAPI schema."""
    from app.main import app
    paths = list(app.openapi()["paths"].keys())
    assert "/api/v1/tasks/" in paths, "GET /api/v1/tasks/ must exist"
    assert "/api/v1/tasks/{task_id}/start" in paths, "POST /api/v1/tasks/{task_id}/start must exist"
    assert "/api/v1/tasks/{task_id}/verify-telegram" in paths, "POST /api/v1/tasks/{task_id}/verify-telegram must exist"
    assert "/api/v1/tasks/{task_id}/verify-youtube" in paths, "POST /api/v1/tasks/{task_id}/verify-youtube must exist"
    assert "/api/v1/tasks/{task_id}/verify-screenshot" in paths, "POST /api/v1/tasks/{task_id}/verify-screenshot must exist"
    assert "/api/v1/admin/tasks/" in paths, "Admin tasks endpoint must exist"
    
    # Secret Room B2B endpoints
    assert "/api/v1/secret/tasks" in paths, "Secret Room GET /tasks must exist"
    assert "/api/v1/secret/tasks/{task_id}" in paths, "Secret Room PUT/DELETE /tasks/{task_id} must exist"
    assert "/api/v1/secret/tasks/{task_id}/toggle-status" in paths, "Secret Room toggle-status must exist"
    assert "/api/v1/secret/tasks/{task_id}/export-excel" in paths, "Secret Room export-excel must exist"
    assert "/api/v1/secret/tasks/{task_id}/export-zip" in paths, "Secret Room export-zip must exist"
    print("All tasks & Secret Room API routes successfully registered and verified in OpenAPI schema!")


async def test_task_report_service_excel_and_zip():
    """Verify Excel and ZIP reports are generated properly with correct data structure."""
    from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
    from app.models.base import Base
    from app.services.tasks.task_report_service import task_report_service
    import zipfile
    from openpyxl import load_workbook

    test_engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    test_session = async_sessionmaker(bind=test_engine, class_=AsyncSession, expire_on_commit=False)

    async with test_session() as session:
        # Create user
        user = User(
            telegram_id=987654321,
            username="esports_pro",
            first_name="Jasur",
            pubg_id="5123456789",
            in_game_name="FX_Sniper"
        )
        session.add(user)
        await session.flush()

        # Create Task
        task = Task(
            title="Instagram Profilga Obuna",
            task_type="instagram",
            action_type="account_follow",
            sponsor_name="Apex Energy",
            target_limit=10,
            current_completions=1,
            status="active",
            verification_method="screenshot_ai",
            target_url="https://instagram.com/apex_energy",
            target_identifier="apex_energy",
            reward_coins=300
        )
        session.add(task)
        await session.flush()

        # Create UserTask completion
        user_task = UserTask(
            user_id=user.id,
            task_id=task.id,
            status="completed",
            order_index=1,
            completed_at=datetime.utcnow(),
            ai_response_log='{"confidence_score": 0.98, "detected_username": "apex_energy"}',
            screenshot_hash="a1b2c3d4e5f67890"
        )
        session.add(user_task)
        await session.commit()

        # Test Excel export
        excel_buf, excel_fname = await task_report_service.export_task_excel(session, task.id)
        assert excel_fname.startswith("fxtdm_task_")
        assert excel_fname.endswith(".xlsx")
        assert "Apex_Energy" in excel_fname or "apex_energy" in excel_fname.lower()
        
        # Verify Excel readable
        wb = load_workbook(excel_buf, read_only=True)
        assert len(wb.sheetnames) >= 1
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        assert len(rows) == 2 # Header + 1 record
        assert rows[0][0] == "№ (Tartib)"
        assert rows[1][0] == 1 # Order index
        assert rows[1][1] == 987654321 # Telegram ID
        assert rows[1][3] == "5123456789" # PUBG ID

        # Test ZIP export
        zip_buf, zip_fname = await task_report_service.export_task_zip(session, task.id)
        assert zip_fname.startswith("fxtdm_task_")
        assert zip_fname.endswith(".zip")
        with zipfile.ZipFile(zip_buf, "r") as zf:
            file_list = zf.namelist()
            assert any(f.endswith(".xlsx") for f in file_list)

    await test_engine.dispose()
    print("Excel (.xlsx) and Proof (.zip) report services fully verified!")


if __name__ == "__main__":
    test_image_hash_service()
    test_task_model_structure()
    asyncio.run(test_ai_task_verifier_prompt_integrity())
    test_api_routes_registered()
    asyncio.run(test_task_report_service_excel_and_zip())
    print("ALL TESTS PASSED SUCCESSFULLY!")
