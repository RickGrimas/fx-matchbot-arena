import os
import sys
import asyncio
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select, delete

# Add project root and backend to python path
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
backend_dir = os.path.join(project_root, "backend")
sys.path.insert(0, backend_dir)
sys.path.insert(0, project_root)

from app.main import app
from app.db.session import AsyncSessionLocal
from app.models.system_issue import SystemIssue
from app.services.telemetry_service import telemetry_service


async def test_client_telemetry():
    print("--- [TEST 1] Testing POST /api/v1/system/client-telemetry ---")
    transport = ASGITransport(app=app)
    
    # 1. Clean up any existing test records
    async with AsyncSessionLocal() as session:
        await session.execute(
            delete(SystemIssue).where(SystemIssue.endpoint == "frontend://threecoin_test")
        )
        await session.commit()
    
    payload = {
        "error_message": "WebGL context lost on 3D Coin canvas with token=my_secret_token_123",
        "stack_trace": "Error: ContextLost\n  at ThreeCoin.svelte:65\n  at HTMLCanvasElement.handleContextLost (ThreeCoin.svelte:57)",
        "component": "ThreeCoin_Test",
        "source_url": "https://fxtdm-frontend.onrender.com/#/tapper",
        "device_info": {
            "ua": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)",
            "screen": "390x844",
            "platform": "ios"
        },
        "telegram_id": 998877665,
        "severity": "P2"
    }

    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        # First request
        resp1 = await ac.post("/api/v1/system/client-telemetry", json=payload)
        assert resp1.status_code == 200, f"Expected 200, got {resp1.status_code}: {resp1.text}"
        data1 = resp1.json()
        assert data1["success"] is True
        issue_id = data1["issue_id"]
        assert issue_id is not None
        print(f"  ✅ Telemetry ingested successfully: issue_id={issue_id}")

        # Verify DB entry & sanitization
        async with AsyncSessionLocal() as session:
            stmt = select(SystemIssue).where(SystemIssue.id == issue_id)
            res = await session.execute(stmt)
            issue = res.scalar_one_or_none()
            assert issue is not None
            assert issue.error_type == "CLIENT_RUNTIME_ERROR"
            assert issue.occurrences_count == 1
            assert issue.endpoint == "frontend://threecoin_test"
            assert "my_secret_token_123" not in issue.error_message
            assert "***REDACTED***" in issue.error_message
            assert "390x844" in issue.stack_trace
            print("  ✅ Database record validated with ***REDACTED*** token sanitization!")

        # Second request (deduplication check)
        resp2 = await ac.post("/api/v1/system/client-telemetry", json=payload)
        assert resp2.status_code == 200
        data2 = resp2.json()
        assert data2["issue_id"] == issue_id

        async with AsyncSessionLocal() as session:
            stmt = select(SystemIssue).where(SystemIssue.id == issue_id)
            res = await session.execute(stmt)
            issue = res.scalar_one_or_none()
            assert issue.occurrences_count == 2
            print(f"  ✅ Deduplication verified: occurrences_count={issue.occurrences_count}")

    print("\n🎉 ALL CLIENT TELEMETRY TESTS PASSED 100%!")


if __name__ == "__main__":
    asyncio.run(test_client_telemetry())
