import asyncio
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from fastapi.testclient import TestClient
from app.main import app
from app.db.session import init_db, AsyncSessionLocal
from app.services.secret_cards_service import secret_cards_service


def test_api_endpoints():
    print("=" * 60)
    print("Testing Cards API Endpoints...")
    print("=" * 60)

    # Initialize DB (local SQLite fallback)
    asyncio.run(init_db())

    test_tid = 9989012345

    # Set known state for user
    async def prepare_user():
        async with AsyncSessionLocal() as db:
            await secret_cards_service.set_user_vip_status(
                db, test_tid, is_vip=True, admin_name="api_test"
            )
            await secret_cards_service.force_unlock_user_cards(
                db, test_tid, all_cards=False, card_ids=[1, 2, 3]
            )
    asyncio.run(prepare_user())

    client = TestClient(app)

    # Test GET /api/v1/cards/state/{telegram_id}
    res = client.get(f"/api/v1/cards/state/{test_tid}")
    print(f"GET /cards/state response code: {res.status_code}")
    data = res.json()
    print(f"GET /cards/state response data: {data}")

    assert res.status_code == 200
    assert "is_vip" in data, "is_vip must be present in response!"
    assert data["is_vip"] is True, f"Expected is_vip=True, got {data['is_vip']}"
    assert data["unlocked_card_ids"] == [1, 2, 3]
    print(">>> SUCCESS: GET /cards/state returns is_vip: True and correct unlocked cards.")

    # Now test VIP revoked
    async def revoke_vip():
        async with AsyncSessionLocal() as db:
            await secret_cards_service.set_user_vip_status(
                db, test_tid, is_vip=False, admin_name="api_test"
            )
    asyncio.run(revoke_vip())

    res_revoked = client.get(f"/api/v1/cards/state/{test_tid}")
    data_revoked = res_revoked.json()
    assert data_revoked["is_vip"] is False
    print(">>> SUCCESS: GET /cards/state returns is_vip: False when revoked.")

    # Test POST /cards/pick/{test_tid}
    print("\nTesting POST /cards/pick endpoint...")
    pick_res = client.post(f"/api/v1/cards/pick/{test_tid}", json={"slot_index": 7})
    assert pick_res.status_code == 200, f"Expected 200, got {pick_res.status_code}: {pick_res.text}"
    pick_data = pick_res.json()
    assert pick_data["success"] is True, f"Pick failed: {pick_data}"
    assert "picked_card" in pick_data, "No picked_card in response"
    assert "all_slots" in pick_data, "No all_slots in response"
    assert len(pick_data["all_slots"]) == 25, f"Expected 25 slots, got {len(pick_data['all_slots'])}"
    assert pick_data["slot_index"] == 7
    picked = pick_data["picked_card"]
    assert picked["stars"] >= 1
    print(f">>> SUCCESS: Picked card #{picked['id']} ({picked.get('code')}) with {picked['stars']} stars! All 25 slots returned.")

    print("\n" + "=" * 60)
    print("ALL API ENDPOINT TESTS PASSED!")
    print("=" * 60)


if __name__ == "__main__":
    test_api_endpoints()
