import asyncio
import os
import sys

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy import select
from app.db.session import AsyncSessionLocal
from app.models.user_bug_report import UserBugReport

async def test_phase3_backend_enhancements():
    print("=== TEST PHASE 3 BACKEND & API ENHANCEMENTS ===")
    async with AsyncSessionLocal() as db:
        # Check a bug report record
        stmt = select(UserBugReport).order_by(UserBugReport.id.desc()).limit(1)
        res = await db.execute(stmt)
        rep = res.scalar_one_or_none()
        
        if not rep:
            print("Creating dummy report for testing...")
            rep = UserBugReport(
                telegram_id=843508714,
                username="test_head_admin",
                first_name="Head Admin Test",
                report_type="suggestion",
                description="Phase 3 Verification Test Murojaat",
                status="pending"
            )
            db.add(rep)
            await db.commit()
            await db.refresh(rep)

        print(f"Testing with Report #{rep.id}: status={rep.status}, telegram_id={rep.telegram_id}")
        
        # Test status update endpoint logic
        from app.api.v1.endpoints.system_telemetry import (
            update_user_bug_report_status,
            BugReportStatusUpdateRequest
        )
        from app.models.admin_user import AdminUser
        
        admin_dummy = AdminUser(
            id=1,
            username="superadmin",
            role="super_admin",
            telegram_id=843508714
        )
        
        # 1. Test status update with admin_notes & notify_user
        payload = BugReportStatusUpdateRequest(
            status="rejected",
            admin_notes="Phase 3 test rejection reason: duplicate submission",
            notify_user=False # don't spam bot in automated test
        )
        
        status_res = await update_user_bug_report_status(
            report_id=rep.id,
            payload=payload,
            db=db,
            admin=admin_dummy
        )
        
        print("Status update result:", status_res)
        assert status_res["success"] is True
        assert status_res["status"] == "rejected"
        assert "dm_sent" in status_res
        assert status_res["dm_sent"] is False # because notify_user=False
        print("✓ update_user_bug_report_status returned dm_sent and updated status successfully!")
        
        # Check DB persistence
        await db.refresh(rep)
        assert rep.status == "rejected"
        assert rep.admin_notes == "Phase 3 test rejection reason: duplicate submission"
        print("✓ Database verified: status='rejected' and admin_notes saved correctly!")

        # Reset status back to pending or in_review
        rep.status = "in_review"
        await db.commit()
        print("✓ Cleaned up test status.")

    print("\nALL PHASE 3 BACKEND TESTS PASSED SUCCESSFULLY! 🚀")

if __name__ == "__main__":
    asyncio.run(test_phase3_backend_enhancements())
