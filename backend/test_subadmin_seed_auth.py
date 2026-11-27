import asyncio
import httpx
from app.main import app
from app.db.session import AsyncSessionLocal, seed_dev_subadmins

async def test_subadmin_authentication():
    print("[TEST] Seeding Dev Sub-Admins and Testing Authentication...")
    
    # 1. Run seed helper
    async with AsyncSessionLocal() as db:
        await seed_dev_subadmins(db)
    print("   [OK] seed_dev_subadmins executed.")

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver/api/v1") as client:
        
        # Test 1: Sub-Admin Ali Hakam (987654321) login with subadmin123
        print("\n1. Testing Sub-Admin Ali Hakam (987654321) login...")
        resp1 = await client.post("/admin/auth/login", json={
            "telegram_id": 987654321,
            "password": "subadmin123",
            "is_desktop": False
        })
        assert resp1.status_code == 200, f"Ali Hakam login failed: {resp1.text}"
        data1 = resp1.json()
        print("   Login Response:", data1)
        assert data1["role"] == "sub_admin", f"Expected role sub_admin, got {data1['role']}"
        assert data1["full_name"] == "Ali Hakam"
        assert data1["requires_otp"] is False
        assert "can_view_matches" in data1["permissions"]
        token1 = data1["access_token"]
        print("   [OK] Ali Hakam JWT issued successfully.")

        # Test 2: Sub-Admin Test Inspector (998877665) login with subadmin123
        print("\n2. Testing Sub-Admin Test Inspector (998877665) login...")
        resp2 = await client.post("/admin/auth/login", json={
            "telegram_id": 998877665,
            "password": "subadmin123",
            "is_desktop": False
        })
        assert resp2.status_code == 200, f"Test Inspector login failed: {resp2.text}"
        data2 = resp2.json()
        print("   Login Response:", data2)
        assert data2["role"] == "sub_admin", f"Expected role sub_admin, got {data2['role']}"
        assert data2["full_name"] == "Test Inspector"
        assert data2["requires_otp"] is False
        assert "can_view_matches" in data2["permissions"]
        token2 = data2["access_token"]
        print("   [OK] Test Inspector JWT issued successfully.")

        # Test 3: Profile Endpoint /admin/auth/me using Sub-Admin Token
        print("\n3. Testing /admin/auth/me with Sub-Admin JWT token...")
        me_resp = await client.get(
            "/admin/auth/me",
            headers={"Authorization": f"Bearer {token1}"}
        )
        assert me_resp.status_code == 200, f"/admin/auth/me failed: {me_resp.text}"
        me_data = me_resp.json()
        print("   Profile Response:", me_data)
        assert me_data["telegram_id"] == 987654321
        assert me_data["role"] == "sub_admin"
        assert "can_view_matches" in me_data["permissions"]
        print("   [OK] Sub-Admin Profile & Permissions returned successfully.")

        # Test 4: Verify Barrier (Secret room should be blocked for Sub-Admin)
        print("\n4. Testing Secret Room isolation for Sub-Admin...")
        secret_resp = await client.get(
            "/secret/spin/matrix",
            headers={"Authorization": f"Bearer {token1}"}
        )
        assert secret_resp.status_code == 403, f"Expected 403 Forbidden for sub-admin on secret room, got {secret_resp.status_code}"
        print("   [OK] Sub-Admin blocked from secret room with 403 Forbidden as expected.")

    print("\n[SUCCESS] All Sub-Admin Seed Handling & Authentication Tests Passed 100%!")


if __name__ == "__main__":
    asyncio.run(test_subadmin_authentication())
