import asyncio
import json
import logging
from httpx import AsyncClient, ASGITransport
from sqlalchemy import select

from app.main import app
from app.db.session import init_db, get_db
from app.models.admin_user import AdminUser, AdminAuditLog
from app.models.system_setting import SystemSetting
from app.core.security import create_access_token, hash_password

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("test_cards")

async def run_tests():
    print("=" * 60)
    print("STARTING BACKEND CARD COLLECTION & LIMITS TESTS")
    print("=" * 60)

    await init_db()

    # 1. Get or create Super Admin
    async for db in get_db():
        stmt = select(AdminUser).where(AdminUser.role == "super_admin")
        res = await db.execute(stmt)
        admin = res.scalars().first()

        if not admin:
            admin = AdminUser(
                telegram_id=999999999,
                username="test_super_admin",
                full_name="Test Super Admin",
                password_hash=hash_password("admin12345"),
                role="super_admin",
                access_level="stealth_master",
                is_active=True,
            )
            db.add(admin)
            await db.commit()
            await db.refresh(admin)
            print("Created test super admin:", admin.id)
        else:
            print("Found existing super admin:", admin.id, admin.username)

        admin_id = admin.id
        break

    token = create_access_token({"sub": str(admin_id), "role": "super_admin", "access_level": "stealth_master"})
    admin_headers = {"Authorization": f"Bearer {token}"}

    # Reset cards_admin_config for clean test run
    async for db in get_db():
        from sqlalchemy import delete
        await db.execute(delete(SystemSetting).where(SystemSetting.key.in_(["cards_admin_config", "fx_admin_cards_config"])))
        await db.commit()
        break

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # TEST 1: Player / Public catalog-config
        print("\n--- TEST 1: GET /api/v1/cards/catalog-config (Player) ---")
        res = await client.get("/api/v1/cards/catalog-config")
        assert res.status_code == 200, f"Expected 200, got {res.status_code}: {res.text}"
        data = res.json()
        print("Player catalog config response keys:", list(data.keys()))
        assert data["base_level_coins"] == 2000
        assert data["formula_mode"] == "exponential"
        assert data["total_cards"] >= 25
        assert len(data["all_cards"]) >= 25
        print(f"PASS: Base level coins={data['base_level_coins']}, Total cards={data['total_cards']}")

        # TEST 2: Admin config
        print("\n--- TEST 2: GET /api/v1/admin/spin/cards/config ---")
        res = await client.get("/api/v1/admin/spin/cards/config", headers=admin_headers)
        assert res.status_code == 200, f"Expected 200, got {res.status_code}: {res.text}"
        data = res.json()
        print("Stats summary:", data["stats_summary"])
        assert data["stats_summary"]["total_cards"] == 25
        assert data["stats_summary"]["standard_count"] == 16
        assert data["stats_summary"]["mythic_count"] == 6
        assert data["stats_summary"]["epic_count"] == 3
        assert len(data["all_cards"]) == 25
        # Verify first card has coin limit 2000
        assert data["all_cards"][0]["coin_limit"] == 2000
        print("PASS: Admin config successfully fetched with 25 PUBG cards & stats summary")

        # TEST 2b: Admin config alias GET /api/v1/admin/cards/config
        print("\n--- TEST 2b: GET /api/v1/admin/cards/config (Alias route) ---")
        res_alias = await client.get("/api/v1/admin/cards/config", headers=admin_headers)
        assert res_alias.status_code == 200
        print("PASS: Alias route /api/v1/admin/cards/config works identically")

        # TEST 3: PUT /api/v1/admin/spin/cards/coin-limits
        print("\n--- TEST 3: PUT /api/v1/admin/spin/cards/coin-limits ---")
        coin_payload = {
            "base_level_coins": 2500,
            "formula_mode": "manual",
            "custom_coin_limits": {"1": 3000, "2": 7000, "25": 1000000000}
        }
        res = await client.put("/api/v1/admin/spin/cards/coin-limits", json=coin_payload, headers=admin_headers)
        assert res.status_code == 200, f"Expected 200, got {res.status_code}: {res.text}"
        data = res.json()
        assert data["base_level_coins"] == 2500
        assert data["formula_mode"] == "manual"
        assert data["custom_coin_limits"]["1"] == 3000
        assert data["custom_coin_limits"]["2"] == 7000
        print("PASS: Coin limits updated successfully")

        # Verify DB SystemSetting persistence
        async for db in get_db():
            stmt = select(SystemSetting).where(SystemSetting.key == "cards_admin_config")
            s = (await db.execute(stmt)).scalar_one()
            saved = json.loads(s.value_json)
            assert saved["base_level_coins"] == 2500
            assert saved["formula_mode"] == "manual"
            assert saved["custom_coin_limits"]["1"] == 3000
            print("PASS: Verified persistence in SystemSetting table with key 'cards_admin_config'")
            break

        # TEST 4: POST /api/v1/admin/spin/cards (Add new custom card)
        print("\n--- TEST 4: POST /api/v1/admin/spin/cards (Add new card) ---")
        new_card_payload = {
            "code": "FX-26",
            "rarity": "mythic",
            "rating": 98,
            "stage": "II",
            "name": {
                "uz": "Olovli Qaqnus X",
                "ru": "Огненный Феникс X",
                "en": "Blazing Phoenix X"
            },
            "subtitle": {
                "uz": "Afsonaviy Olovli Hukmdor",
                "ru": "Легендарный огненный владыка",
                "en": "Legendary Infernal Sovereign"
            },
            "weaponTag": "M416 & AWM // INFERNO",
            "emblemIcon": "local_fire_department",
            "ornament": "phoenix_wings",
            "image": "/images/cards/card_26.png",
            "stats": {"atk": 99, "def": 95, "spd": 98},
            "coin_limit": 50000000,
            "is_active": True
        }
        res = await client.post("/api/v1/admin/spin/cards", json=new_card_payload, headers=admin_headers)
        assert res.status_code == 201, f"Expected 201, got {res.status_code}: {res.text}"
        card_res = res.json()
        card_item = card_res["card"]
        print("Created card:", card_item["id"], card_item["code"], card_item["name"])
        assert card_item["id"] == 26
        assert card_item["code"] == "FX-26"
        assert card_item["rarity"] == "mythic"
        assert card_item["coin_limit"] == 50000000
        assert card_item["is_custom"] == True
        print("PASS: Custom card #26 created with unique ID and registered coin limit")

        # TEST 5: GET /api/v1/admin/spin/cards/26 (Single card fetch)
        print("\n--- TEST 5: GET /api/v1/admin/spin/cards/26 ---")
        res = await client.get("/api/v1/admin/spin/cards/26", headers=admin_headers)
        assert res.status_code == 200, f"Expected 200, got {res.status_code}: {res.text}"
        single_card = res.json()
        assert single_card["id"] == 26
        assert single_card["coin_limit"] == 50000000
        print("PASS: Fetched single card #26 correctly")

        # TEST 6: PUT /api/v1/admin/spin/cards/26 (Update custom card)
        print("\n--- TEST 6: PUT /api/v1/admin/spin/cards/26 (Update custom card) ---")
        update_payload = {
            "rating": 100,
            "name": {
                "uz": "Olovli Qaqnus X (Yangilangan)",
                "ru": "Огненный Феникс X (Обновленный)",
                "en": "Blazing Phoenix X (Updated)"
            },
            "coin_limit": 60000000
        }
        res = await client.put("/api/v1/admin/spin/cards/26", json=update_payload, headers=admin_headers)
        assert res.status_code == 200, f"Expected 200, got {res.status_code}: {res.text}"
        updated_card = res.json()["card"]
        assert updated_card["rating"] == 100
        assert updated_card["coin_limit"] == 60000000
        assert "Yangilangan" in updated_card["name"]["uz"]
        print("PASS: Custom card #26 updated successfully")

        # TEST 7: PUT /api/v1/admin/spin/cards/1 (Update base card override)
        print("\n--- TEST 7: PUT /api/v1/admin/spin/cards/1 (Base card override) ---")
        base_update = {
            "rating": 99,
            "weaponTag": "TACTICAL OPERATIVE // RAVEN CLAW PRO",
            "coin_limit": 3500
        }
        res = await client.put("/api/v1/admin/spin/cards/1", json=base_update, headers=admin_headers)
        assert res.status_code == 200, f"Expected 200, got {res.status_code}: {res.text}"
        b_card = res.json()["card"]
        assert b_card["id"] == 1
        assert b_card["rating"] == 99
        assert b_card["coin_limit"] == 3500
        assert b_card["weaponTag"] == "TACTICAL OPERATIVE // RAVEN CLAW PRO"
        print("PASS: Base card #1 override applied cleanly")

        # TEST 8: GET /api/v1/cards/catalog-config (Verify player sees custom card and limits)
        print("\n--- TEST 8: GET /api/v1/cards/catalog-config (Player sees 26 cards) ---")
        res = await client.get("/api/v1/cards/catalog-config")
        assert res.status_code == 200
        data = res.json()
        assert data["total_cards"] == 26
        assert len(data["all_cards"]) == 26
        assert data["all_cards"][25]["id"] == 26
        assert data["all_cards"][25]["coin_limit"] == 60000000
        print("PASS: Player endpoint reflects custom cards and updated limits")

        # TEST 9: Check Admin Audit Logs
        print("\n--- TEST 9: Verify Admin Audit Logs ---")
        async for db in get_db():
            stmt = select(AdminAuditLog).order_by(AdminAuditLog.id.desc()).limit(10)
            logs = (await db.execute(stmt)).scalars().all()
            actions = [l.action for l in logs]
            print("Recent admin actions:", actions)
            assert "UPDATE_CARDS_COIN_LIMITS" in actions
            assert "CREATE_CARD" in actions
            assert "UPDATE_CARD" in actions
            print("PASS: Admin audit logs verified")
            break

        # TEST 10: DELETE /api/v1/admin/spin/cards/26 (Delete custom card)
        print("\n--- TEST 10: DELETE /api/v1/admin/spin/cards/26 ---")
        res = await client.delete("/api/v1/admin/spin/cards/26", headers=admin_headers)
        assert res.status_code == 200
        print("PASS: Custom card #26 deleted successfully")

        # TEST 11: DELETE /api/v1/admin/spin/cards/1 (Deactivate base card)
        print("\n--- TEST 11: DELETE /api/v1/admin/spin/cards/1 ---")
        res = await client.delete("/api/v1/admin/spin/cards/1", headers=admin_headers)
        assert res.status_code == 200
        data = res.json()
        print("Deactivate message:", data["message"])
        # Verify base card 1 is now marked is_active == False
        res = await client.get("/api/v1/admin/spin/cards/1", headers=admin_headers)
        assert res.status_code == 200
        assert res.json()["is_active"] == False
        print("PASS: Base card #1 deactivated cleanly without deleting catalog record")

    print("\n" + "=" * 60)
    print("ALL 11 TESTS PASSED WITH 100% SUCCESS!")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(run_tests())
