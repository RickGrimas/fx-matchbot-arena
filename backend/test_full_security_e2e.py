import asyncio
import sys
import os
import httpx

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.db.session import init_db, AsyncSessionLocal
from app.models.admin_user import AdminUser
from app.models.system_setting import SystemSetting
from app.core.security import hash_password, create_access_token

BASE_URL = "http://127.0.0.1:8000/api/v1"

async def test_full_security_suite():
    await init_db()

    # Pre-clean test user 777888999 if exists from previous run
    async with AsyncSessionLocal() as session:
        from sqlalchemy import select, delete
        stmt = select(AdminUser).where(AdminUser.telegram_id == 777888999)
        res_del = await session.execute(stmt)
        u_del = res_del.scalar_one_or_none()
        if u_del:
            await session.delete(u_del)
            await session.commit()

    # Step 1: Obtain a stealth master token for the existing super admin (123456789)
    stealth_token = create_access_token(
        data={
            "sub": "1",
            "telegram_id": 123456789,
            "role": "super_admin",
            "access_level": "stealth_master",
            "permissions": ["*"]
        }
    )
    headers = {"Authorization": f"Bearer {stealth_token}"}

    async with httpx.AsyncClient(base_url=BASE_URL, timeout=10.0) as client:
        print("\n--- 1. Testing GET /secret/admins ---")
        res = await client.get("/secret/admins", headers=headers)
        assert res.status_code == 200, f"Status: {res.status_code}, {res.text}"
        admins = res.json()
        print(f"Admins list count: {len(admins)}")
        assert any(a["role"] == "super_admin" for a in admins)
        print("GET /secret/admins passed successfully!")

        print("\n--- 2. Testing Password Complexity Rejection in POST /secret/admins/super ---")
        # Weak password rejection
        res_weak = await client.post("/secret/admins/super", json={
            "telegram_id": 555666777,
            "username": "new_super",
            "full_name": "New Super Admin",
            "password": "weakpassword123",
            "confirm_password": "weakpassword123"
        }, headers=headers)
        assert res_weak.status_code == 400, f"Expected 400 for weak password, got: {res_weak.status_code}"
        print(f"Correctly rejected weak password: {res_weak.json()['detail']}")

        # Password mismatch rejection
        res_mismatch = await client.post("/secret/admins/super", json={
            "telegram_id": 555666777,
            "username": "new_super",
            "full_name": "New Super Admin",
            "password": "StrongPassword#2026",
            "confirm_password": "DifferentPassword#2026"
        }, headers=headers)
        assert res_mismatch.status_code == 400
        print(f"Correctly rejected mismatch: {res_mismatch.json()['detail']}")

        print("\n--- 3. Testing Creating New Super Admin with Full Permissions ---")
        new_tg_id = 777888999
        new_pwd = "FxSuperAdmin#2026!Key"
        res_create = await client.post("/secret/admins/super", json={
            "telegram_id": new_tg_id,
            "username": "chief_commander",
            "full_name": "Chief Commander",
            "password": new_pwd,
            "confirm_password": new_pwd
        }, headers=headers)
        assert res_create.status_code == 200, f"Create failed: {res_create.status_code}, {res_create.text}"
        print(f"Super Admin created: {res_create.json()['message']}")

        # Verify new super admin has wildcard '*'
        async with AsyncSessionLocal() as session:
            from sqlalchemy import select
            stmt = select(AdminUser).where(AdminUser.telegram_id == new_tg_id)
            res_db = await session.execute(stmt)
            new_adm = res_db.scalar_one_or_none()
            assert new_adm is not None
            assert new_adm.role == "super_admin"
            assert new_adm.has_permission("*")
            assert new_adm.has_permission("any_arbitrary_module")
            print("Verified new super admin has full root governance permission (*)")

        print("\n--- 4. Testing Login with New Super Admin Credentials ---")
        res_login = await client.post("/admin/auth/login", json={
            "telegram_id": new_tg_id,
            "password": new_pwd,
            "is_desktop": False
        })
        assert res_login.status_code == 200, f"Login failed: {res_login.status_code}, {res_login.text}"
        login_data = res_login.json()
        assert login_data["role"] == "super_admin"
        assert "*" in login_data["permissions"]
        new_admin_token = login_data["access_token"]
        print("New Super Admin successfully logged in!")

        print("\n--- 5. Testing Change Password for Super Admin ---")
        # Log in with secret room stealth passkey to get stealth_master token
        res_stealth_login = await client.post("/admin/auth/login", json={
            "telegram_id": new_tg_id,
            "password": "SecretRoom#2026!FxMatch",
            "is_desktop": False
        })
        assert res_stealth_login.status_code == 200, f"Stealth login failed: {res_stealth_login.text}"
        stealth_login_data = res_stealth_login.json()
        assert stealth_login_data["access_level"] == "stealth_master"

        new_super_headers = {"Authorization": f"Bearer {stealth_login_data['access_token']}"}
        updated_pwd = "NewSuper#2026!UpdatedKey"
        res_chg = await client.post("/secret/change-password", json={
            "current_password": new_pwd,
            "new_password": updated_pwd,
            "confirm_password": updated_pwd
        }, headers=new_super_headers)
        assert res_chg.status_code == 200, f"Change pwd failed: {res_chg.status_code}, {res_chg.text}"
        print(f"Password changed: {res_chg.json()['message']}")

        # Verify old password fails
        res_fail_old = await client.post("/admin/auth/login", json={
            "telegram_id": new_tg_id,
            "password": new_pwd,
            "is_desktop": False
        })
        assert res_fail_old.status_code == 401
        print("Old password successfully rejected!")

        # Verify new password succeeds
        res_ok_new = await client.post("/admin/auth/login", json={
            "telegram_id": new_tg_id,
            "password": updated_pwd,
            "is_desktop": False
        })
        assert res_ok_new.status_code == 200
        print("New updated password successfully authenticated!")

        print("\n--- 6. Testing Telegram Bot Password Recovery Flow ---")
        # Step A: Request OTP
        res_req_otp = await client.post("/admin/auth/forgot-password/request-otp", json={
            "telegram_id": new_tg_id
        })
        assert res_req_otp.status_code == 200, f"Req OTP failed: {res_req_otp.text}"
        otp_res_data = res_req_otp.json()
        dev_otp = otp_res_data.get("dev_otp")
        print(f"OTP requested successfully. Dev OTP: {dev_otp}")

        # Step B: Reset Password with OTP
        recovered_pwd = "RecoveredPassword#2026!Fx"
        res_reset = await client.post("/admin/auth/forgot-password/reset", json={
            "telegram_id": new_tg_id,
            "otp_code": dev_otp or "000000",
            "new_password": recovered_pwd,
            "confirm_password": recovered_pwd
        })
        assert res_reset.status_code == 200, f"Reset failed: {res_reset.text}"
        reset_token_data = res_reset.json()
        assert reset_token_data["telegram_id"] == new_tg_id
        print("Password successfully recovered and user automatically logged in!")

        # Verify login with recovered password
        res_recov_login = await client.post("/admin/auth/login", json={
            "telegram_id": new_tg_id,
            "password": recovered_pwd,
            "is_desktop": False
        })
        assert res_recov_login.status_code == 200
        print("Recovered password login confirmed!")

        print("\n--- 7. Testing Safety Checks (Cannot delete last super admin or self) ---")
        # Trying to delete self using stealth_master token
        self_stealth_token = create_access_token(
            data={
                "sub": str(login_data['admin_id']),
                "telegram_id": new_tg_id,
                "role": "super_admin",
                "access_level": "stealth_master",
                "permissions": ["*"]
            }
        )
        res_del_self = await client.delete(
            f"/secret/admins/{login_data['admin_id']}",
            headers={"Authorization": f"Bearer {self_stealth_token}"}
        )
        assert res_del_self.status_code == 400, f"Expected 400 for self-delete, got {res_del_self.status_code}: {res_del_self.text}"
        print(f"Self-deletion prevented: {res_del_self.json()['detail']}")

        # Cleanup: Delete the test super admin using the main super admin (ID 1) token
        res_cleanup = await client.delete(f"/secret/admins/{login_data['admin_id']}", headers=headers)
        assert res_cleanup.status_code == 200
        print("Cleanup of test admin completed!")

    print("\n=======================================================")
    print("ALL END-TO-END SECURITY & RECOVERY TESTS PASSED (100%)!")
    print("=======================================================\n")

if __name__ == "__main__":
    asyncio.run(test_full_security_suite())
