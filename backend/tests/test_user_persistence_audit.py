import asyncio
import json
import os
import sys
from datetime import datetime

# Add backend directory to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sqlalchemy import select
from fastapi.testclient import TestClient

from app.main import app
from app.db.session import init_db, AsyncSessionLocal
from app.models.user import User
from app.models.system_setting import SystemSetting
from app.bot.utils import get_or_create_user, get_user_language, set_user_language
from app.services.secret_cards_service import secret_cards_service


async def run_persistence_audit():
    print("=" * 70)
    print("STARTING BACKEND & BOT PERSISTENCE AUDIT TEST")
    print("=" * 70)

    # 1. Initialize DB
    await init_db()

    test_telegram_id = 7779888111
    initial_username = "AlphaSoldier"

    # Clean up any leftover test data
    async with AsyncSessionLocal() as session:
        # Delete user
        u_res = await session.execute(select(User).where(User.telegram_id == test_telegram_id))
        u = u_res.scalar_one_or_none()
        if u:
            await session.delete(u)
        # Delete system settings
        for key in [f"user_cards_{test_telegram_id}", f"user_vip_{test_telegram_id}"]:
            s_res = await session.execute(select(SystemSetting).where(SystemSetting.key == key))
            st = s_res.scalar_one_or_none()
            if st:
                await session.delete(st)
        await session.commit()

    print("\n[PHASE 1] Initial User Creation & Onboarding via Bot/WebApp...")
    # Step 1: User starts bot for the first time
    user = await get_or_create_user(telegram_id=test_telegram_id, username=initial_username)
    assert user is not None
    assert user.telegram_id == test_telegram_id
    assert user.coins == 0
    assert user.elo_rating == 0.0
    print(f" -> User created: ID={user.id}, TG_ID={user.telegram_id}, lang={user.language}")

    # Step 2: User sets language to Russian in bot settings
    await set_user_language(test_telegram_id, "ru")
    lang_check = await get_user_language(test_telegram_id)
    assert lang_check == "ru"
    print(f" -> User changed language to: {lang_check}")

    # Step 3: User configures profile, plays matches, earns coins & rating
    async with AsyncSessionLocal() as session:
        u_res = await session.execute(select(User).where(User.telegram_id == test_telegram_id))
        user_db = u_res.scalar_one()
        user_db.pubg_id = "512839201"
        user_db.in_game_name = "Fx_Vortex"
        user_db.first_name = "Jamshid"
        user_db.bio = "Sniper legend | Fx Clan leader"
        user_db.server = "Yevropa"
        user_db.device = "90 FPS"
        user_db.play_style = "Sniper"
        user_db.elo_rating = 1845.5
        user_db.matches_played = 42
        user_db.wins = 35
        user_db.losses = 7
        user_db.coins = 6500
        user_db.energy = 850
        await session.commit()
    print(" -> User profile, stats (ELO=1845.5, W=35, L=7), and coins (6500) successfully saved in DB.")

    # Step 4: User unlocks cards and receives VIP status
    async with AsyncSessionLocal() as session:
        # Unlock cards: [1, 2, 7, 18, 25], active locked card being tapped: 19
        card_data = {
            "unlocked_card_ids": [1, 2, 7, 18, 25],
            "unlocked_card_levels": {"1": 4, "2": 3, "7": 2, "18": 1, "25": 1},
            "active_card_id": 19,
            "active_card_taps": 350,
            "current_level": 6,
        }
        card_setting = SystemSetting(
            key=f"user_cards_{test_telegram_id}",
            value_json=json.dumps(card_data),
            description="Audit test card collection",
            updated_by=str(test_telegram_id)
        )
        session.add(card_setting)

        # VIP status
        await secret_cards_service.set_user_vip_status(
            session,
            telegram_id=test_telegram_id,
            is_vip=True,
            reason="Grandmaster tournament supporter",
            admin_name="super_admin"
        )
        await session.commit()
    print(" -> User cards [1, 2, 7, 18, 25] and VIP status saved in DB.")

    # SNAPSHOT INITIAL DATA
    async with AsyncSessionLocal() as session:
        u_res = await session.execute(select(User).where(User.telegram_id == test_telegram_id))
        saved_user = u_res.scalar_one()
        snapshot = {
            "telegram_id": saved_user.telegram_id,
            "pubg_id": saved_user.pubg_id,
            "in_game_name": saved_user.in_game_name,
            "first_name": saved_user.first_name,
            "bio": saved_user.bio,
            "server": saved_user.server,
            "device": saved_user.device,
            "play_style": saved_user.play_style,
            "language": saved_user.language,
            "elo_rating": saved_user.elo_rating,
            "matches_played": saved_user.matches_played,
            "wins": saved_user.wins,
            "losses": saved_user.losses,
            "coins": saved_user.coins,
            "energy": saved_user.energy,
        }
    print(f"\n[PHASE 2] Pre-Delete / Pre-Block Snapshot: {snapshot}")

    print("\n[PHASE 3] Simulating User Deleting Bot Chat / Blocking Bot / Leaving...")
    print(" -> In Telegram architecture, client-side actions (delete chat, stop bot) do NOT trigger DB deletion.")
    print(" -> Database remains 100% persistent on the server.")

    print("\n[PHASE 4] Simulating User Returning Later (Same telegram_id), executing /start...")
    # New username in Telegram (e.g. user updated handle to @AlphaVortex_UZ)
    new_username = "AlphaVortex_UZ"
    restarted_user = await get_or_create_user(telegram_id=test_telegram_id, username=new_username)

    # VERIFY PERSISTENCE AFTER /start
    assert restarted_user.telegram_id == snapshot["telegram_id"], "telegram_id changed!"
    assert restarted_user.pubg_id == snapshot["pubg_id"], "pubg_id was lost/reset!"
    assert restarted_user.in_game_name == snapshot["in_game_name"], "in_game_name was lost/reset!"
    assert restarted_user.first_name == snapshot["first_name"], "first_name was lost/reset!"
    assert restarted_user.bio == snapshot["bio"], "bio was lost/reset!"
    assert restarted_user.server == snapshot["server"], "server was lost/reset!"
    assert restarted_user.device == snapshot["device"], "device was lost/reset!"
    assert restarted_user.play_style == snapshot["play_style"], "play_style was lost/reset!"
    assert restarted_user.language == snapshot["language"], "language was reset to uz default!"
    assert restarted_user.elo_rating == snapshot["elo_rating"], "elo_rating was reset!"
    assert restarted_user.matches_played == snapshot["matches_played"], "matches_played was reset!"
    assert restarted_user.wins == snapshot["wins"], "wins count was reset!"
    assert restarted_user.losses == snapshot["losses"], "losses count was reset!"
    assert restarted_user.coins == snapshot["coins"], "coins balance was reset!"
    assert restarted_user.username == new_username, "username failed to update smoothly!"
    print(">>> SUCCESS: /start safely preserved ALL 14 core user attributes and smoothly updated username!")

    print("\n[PHASE 5] Simulating WebApp (TMA) Startup by Returning User...")
    client = TestClient(app)

    # 1. WebApp Auth API (/api/v1/users/auth)
    auth_resp = client.post("/api/v1/users/auth", json={"telegram_id": test_telegram_id, "username": new_username})
    assert auth_resp.status_code == 200, f"Auth failed with code {auth_resp.status_code}"
    auth_data = auth_resp.json()
    assert auth_data["pubg_id"] == "512839201", "Auth returned empty/corrupted pubg_id!"
    assert auth_data["in_game_name"] == "Fx_Vortex", "Auth returned corrupted in_game_name!"
    assert auth_data["elo_rating"] == 1845.5, "Auth returned corrupted elo_rating!"
    assert auth_data["wins"] == 35, "Auth returned corrupted wins!"
    assert auth_data["coins"] == 6500, "Auth returned corrupted coins!"
    print(">>> SUCCESS: POST /users/auth returned 100% complete and intact profile data.")

    # 2. Coin State API (/api/v1/coins/state/{telegram_id})
    coin_resp = client.get(f"/api/v1/coins/state/{test_telegram_id}")
    assert coin_resp.status_code == 200, f"Coin state failed with code {coin_resp.status_code}"
    coin_data = coin_resp.json()
    assert coin_data["coins"] == 6500, f"Expected 6500 coins, got {coin_data['coins']}"
    assert coin_data["energy"] >= 850, "Energy level dropped below prior state!"
    print(f">>> SUCCESS: GET /coins/state preserved coins={coin_data['coins']} and regenerated energy={coin_data['energy']}.")

    # 3. Card State API (/api/v1/cards/state/{telegram_id})
    card_resp = client.get(f"/api/v1/cards/state/{test_telegram_id}")
    assert card_resp.status_code == 200, f"Card state failed with code {card_resp.status_code}"
    card_data = card_resp.json()
    assert card_data["unlocked_card_ids"] == [1, 2, 7, 18, 25], f"Cards corrupted: {card_data['unlocked_card_ids']}"
    assert card_data["unlocked_card_levels"]["1"] == 4, "Card level 1 corrupted!"
    assert card_data["active_card_id"] == 19, f"Active card corrupted! Got: {card_data.get('active_card_id')}"
    assert card_data["active_card_taps"] == 350, "Active card taps corrupted!"
    assert card_data["is_vip"] is True, "VIP status lost!"
    print(f">>> SUCCESS: GET /cards/state returned full card collection: {card_data['unlocked_card_ids']} and VIP={card_data['is_vip']}.")

    # 4. VIP Status API (/api/v1/cards/vip-status/{telegram_id})
    vip_resp = client.get(f"/api/v1/cards/vip-status/{test_telegram_id}")
    assert vip_resp.status_code == 200
    vip_data = vip_resp.json()
    assert vip_data["is_vip"] is True
    assert vip_data["reason"] == "Grandmaster tournament supporter"
    print(f">>> SUCCESS: GET /cards/vip-status confirmed VIP status is active with reason: '{vip_data['reason']}'.")

    # 5. Clean up test record after audit
    async with AsyncSessionLocal() as session:
        u_res = await session.execute(select(User).where(User.telegram_id == test_telegram_id))
        u = u_res.scalar_one_or_none()
        if u:
            await session.delete(u)
        for key in [f"user_cards_{test_telegram_id}", f"user_vip_{test_telegram_id}"]:
            s_res = await session.execute(select(SystemSetting).where(SystemSetting.key == key))
            st = s_res.scalar_one_or_none()
            if st:
                await session.delete(st)
        await session.commit()
    print("\n[PHASE 6] Cleaned up temporary test user record.")

    print("\n" + "=" * 70)
    print("ALL AUDIT VERIFICATIONS PASSED SUCCESSFULLY!")
    print("=" * 70)


if __name__ == "__main__":
    asyncio.run(run_persistence_audit())
