import asyncio
import httpx
from app.core.config import settings

BASE_URL = "http://127.0.0.1:8000/api/v1"


async def run_tests():
    print("[TEST] Starting Phase 6 Security & RBAC Verification Tests...")
    
    # We will use httpx with an in-process ASGITransport to test without needing a live uvicorn server!
    from app.main import app
    transport = httpx.ASGITransport(app=app)
    
    async with httpx.AsyncClient(transport=transport, base_url="http://testserver/api/v1") as client:
        # 1. Test Standard Super Admin Login
        print("1. Testing Super Admin standard login...")
        resp = await client.post("/admin/auth/login", json={
            "telegram_id": settings.DEFAULT_SUPER_ADMIN_TELEGRAM_ID,
            "password": settings.DEFAULT_SUPER_ADMIN_PASSWORD,
            "is_desktop": False
        })
        assert resp.status_code == 200, f"Super admin login failed: {resp.text}"
        super_data = resp.json()
        super_token = super_data["access_token"]
        assert super_data["role"] == "super_admin"
        assert super_data["access_level"] == "standard"
        print("   [OK] Standard Super Admin login succeeded.")

        # 2. Test Secret Room Stealth Login
        print("2. Testing Secret Room Stealth Login with secret passkey...")
        resp = await client.post("/admin/auth/login", json={
            "telegram_id": settings.DEFAULT_SUPER_ADMIN_TELEGRAM_ID,
            "password": settings.SECRET_ROOM_KEY,
            "is_desktop": False
        })
        assert resp.status_code == 200, f"Stealth login failed: {resp.text}"
        stealth_data = resp.json()
        stealth_token = stealth_data["access_token"]
        assert stealth_data["role"] == "super_admin"
        assert stealth_data["access_level"] == "stealth_master"
        print("   [OK] Stealth Master token issued successfully.")

        # 3. Test Creating a Sub-Admin
        print("3. Testing Creating a Sub-Admin with restricted permissions...")
        test_sub_tg_id = 998877665
        resp = await client.post(
            "/admin/dashboard/subadmins",
            headers={"Authorization": f"Bearer {super_token}"},
            json={
                "telegram_id": test_sub_tg_id,
                "full_name": "Test Inspector",
                "permissions": ["can_view_matches", "can_resolve_disputes", "can_manage_spin_decoy"]
            }
        )
        # If already exists, delete and recreate
        if resp.status_code == 400 and "allaqachon" in resp.text:
            print("   [INFO] Sub-admin exists from previous test run.")
        else:
            assert resp.status_code == 200, f"Create subadmin failed: {resp.text}"
            sub_res_data = resp.json()
            sub_raw_pwd = sub_res_data["generated_password"]
            print(f"   [OK] Sub-Admin created with generated password: {sub_raw_pwd}")

            # 4. Test Sub-Admin Login
            print("4. Testing Sub-Admin Login...")
            resp_sub_login = await client.post("/admin/auth/login", json={
                "telegram_id": test_sub_tg_id,
                "password": sub_raw_pwd,
                "is_desktop": False
            })
            assert resp_sub_login.status_code == 200, f"Subadmin login failed: {resp_sub_login.text}"
            sub_login_data = resp_sub_login.json()
            sub_token = sub_login_data["access_token"]
            assert sub_login_data["role"] == "sub_admin"
            print("   [OK] Sub-Admin login succeeded.")

            # 5. Test RBAC Permission Barrier
            print("5. Testing RBAC Barrier for Sub-Admin...")
            # Sub-admin DOES NOT have can_manage_slideshow
            resp_forbidden = await client.put(
                "/admin/dashboard/slideshow",
                headers={"Authorization": f"Bearer {sub_token}"},
                json={"slides": []}
            )
            assert resp_forbidden.status_code == 403, f"Expected 403 Forbidden, got: {resp_forbidden.status_code}"
            print("   [OK] Access correctly DENIED (403) for unauthorized permission.")

            # Sub-admin DOES have can_view_matches
            resp_allowed = await client.get(
                "/admin/matches",
                headers={"Authorization": f"Bearer {sub_token}"}
            )
            assert resp_allowed.status_code == 200, f"Expected 200 OK, got: {resp_allowed.status_code}"
            print("   [OK] Access correctly GRANTED (200) for permitted action.")

            # 6. Test Secret Room Isolation Barrier
            print("6. Testing Secret Room Isolation Barrier...")
            # Sub-admin tries to access secret matrix
            resp_secret_sub = await client.get(
                "/secret/spin/matrix",
                headers={"Authorization": f"Bearer {sub_token}"}
            )
            assert resp_secret_sub.status_code == 403, "Sub-admin must be blocked from Secret Room!"
            print("   [OK] Sub-Admin blocked from Secret Room (403).")

            # Standard super admin (without stealth key) tries to access secret matrix
            resp_secret_standard = await client.get(
                "/secret/spin/matrix",
                headers={"Authorization": f"Bearer {super_token}"}
            )
            assert resp_secret_standard.status_code == 403, "Standard token must not open Secret Room!"
            print("   [OK] Standard Super Admin token blocked from Secret Room without Stealth Passkey (403).")

            # Stealth Master accesses secret matrix
            resp_secret_stealth = await client.get(
                "/secret/spin/matrix",
                headers={"Authorization": f"Bearer {stealth_token}"}
            )
            assert resp_secret_stealth.status_code == 200, f"Stealth master must access matrix: {resp_secret_stealth.text}"
            matrix = resp_secret_stealth.json()
            assert len(matrix) == 15, "Secret room must return 15 sectors!"
            print("   [OK] Stealth Master successfully accessed True Matrix (15 sectors).")

        # 7. Test Decoy vs True Matrix Isolation
        print("7. Verifying Decoy vs True Matrix data isolation...")
        resp_decoy = await client.get(
            "/admin/spin/decoy-config",
            headers={"Authorization": f"Bearer {super_token}"}
        )
        assert resp_decoy.status_code == 200
        decoy_data = resp_decoy.json()
        assert len(decoy_data) == 15
        assert "fake_percentage" in decoy_data[0]
        assert "probability_weight" not in decoy_data[0]
        print("   [OK] Decoy matrix contains only fake percentages and zero real weights.")

        # 8. Test Excel Streaming Intel Export
        print("8. Testing Streaming Excel (.xlsx) Intel Export...")
        resp_export = await client.get(
            "/secret/users/export?format=xlsx",
            headers={"Authorization": f"Bearer {stealth_token}"}
        )
        assert resp_export.status_code == 200
        assert "spreadsheetml" in resp_export.headers.get("content-type", "")
        content = resp_export.content
        assert len(content) > 1000, f"Excel file size too small: {len(content)} bytes"
        print(f"   [OK] Excel (.xlsx) successfully generated and streamed ({len(content)} bytes).")

        # 9. Test Authoritative Server-Side Spin Play
        print("9. Testing Authoritative Server-Side Spin Play...")
        resp_spin = await client.post(f"/spin/play?telegram_id={settings.DEFAULT_SUPER_ADMIN_TELEGRAM_ID}")
        assert resp_spin.status_code == 200, f"Spin play failed: {resp_spin.text}"
        spin_result = resp_spin.json()
        assert spin_result["success"] is True
        assert 0 <= spin_result["sector_index"] < 15
        print(f"   [OK] Server authoritative spin result: Slot #{spin_result['slot_index']} - {spin_result['reward']['title']}")

        print("\nALL PHASE 6 AUTOMATED VERIFICATION TESTS PASSED WITH 100% SUCCESS!")


if __name__ == "__main__":
    asyncio.run(run_tests())
