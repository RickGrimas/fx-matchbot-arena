import asyncio
import json
from datetime import datetime
from sqlalchemy import text, select
from app.db.session import engine, AsyncSessionLocal
from app.core.config import settings
from app.core.security import hash_password
from app.models.base import Base
from app.models.admin_user import AdminUser, AdminPermission
from app.models.spin_reward import SpinRewardSecret, SpinRewardDecoy
from app.models.system_setting import SystemSetting


DEFAULT_15_REWARDS = [
    {"slot": 1, "title": "60 UC", "type": "uc", "amount": 60.0, "real_weight": 0.05, "fake_pct": 5.0, "daily_max": 2, "icon": "uc_gold", "color": "#EAB308"},
    {"slot": 2, "title": "+1.0 Ball", "type": "ball", "amount": 1.0, "real_weight": 10.0, "fake_pct": 10.0, "daily_max": 0, "icon": "ball_purple", "color": "#A855F7"},
    {"slot": 3, "title": "Qalqon", "type": "shield", "amount": 1.0, "real_weight": 5.0, "fake_pct": 8.0, "daily_max": 10, "icon": "shield_blue", "color": "#3B82F6"},
    {"slot": 4, "title": "X3 Ball", "type": "ball", "amount": 3.0, "real_weight": 1.0, "fake_pct": 4.0, "daily_max": 2, "icon": "fire_multiplier", "color": "#FF0055"},
    {"slot": 5, "title": "X2 Ball", "type": "ball", "amount": 2.0, "real_weight": 4.0, "fake_pct": 6.0, "daily_max": 15, "icon": "fire_multiplier", "color": "#EF4444"},
    {"slot": 6, "title": "+0.5 Ball", "type": "ball", "amount": 0.5, "real_weight": 15.0, "fake_pct": 12.0, "daily_max": 0, "icon": "ball_cyan", "color": "#14B8A6"},
    {"slot": 7, "title": "30 UC", "type": "uc", "amount": 30.0, "real_weight": 2.0, "fake_pct": 5.0, "daily_max": 3, "icon": "uc_gold", "color": "#F59E0B"},
    {"slot": 8, "title": "VIP", "type": "ticket", "amount": 1.0, "real_weight": 0.5, "fake_pct": 3.0, "daily_max": 1, "icon": "vip_ticket", "color": "#8B5CF6"},
    {"slot": 9, "title": "+0.2 Ball", "type": "ball", "amount": 0.2, "real_weight": 25.0, "fake_pct": 14.0, "daily_max": 0, "icon": "ball_plus", "color": "#10B981"},
    {"slot": 10, "title": "Kupon", "type": "ticket", "amount": 1.0, "real_weight": 6.0, "fake_pct": 7.0, "daily_max": 20, "icon": "coupon_orange", "color": "#F97316"},
    {"slot": 11, "title": "Prem Kupon", "type": "ticket", "amount": 1.0, "real_weight": 3.0, "fake_pct": 4.0, "daily_max": 5, "icon": "coupon_purple", "color": "#D946EF"},
    {"slot": 12, "title": "+1 Omad", "type": "ticket", "amount": 1.0, "real_weight": 8.0, "fake_pct": 8.0, "daily_max": 0, "icon": "luck_refresh", "color": "#22C55E"},
    {"slot": 13, "title": "+0.1 Ball", "type": "ball", "amount": 0.1, "real_weight": 30.0, "fake_pct": 16.0, "daily_max": 0, "icon": "ball_star", "color": "#64748B"},
    {"slot": 14, "title": "+500 FXC", "type": "coin", "amount": 500.0, "real_weight": 6.0, "fake_pct": 7.0, "daily_max": 10, "icon": "fxc_coin", "color": "#00F0FF"},
    {"slot": 15, "title": "Airdrop", "type": "item", "amount": 1.0, "real_weight": 0.2, "fake_pct": 2.0, "daily_max": 1, "icon": "airdrop_box", "color": "#DC2626"}
]


async def run_phase6_migration():
    print("[Phase 6] Starting Database Migration & Schema Creation...")

    async with engine.begin() as conn:
        # Create all tables defined in Base
        print("[DB] Creating tables (admin_users, admin_permissions, spin_rewards, etc.)...")
        await conn.run_sync(Base.metadata.create_all)
        print("[DB] Base tables created / verified!")

    async with AsyncSessionLocal() as session:
        # 1. Seed initial Super Admin if not exists
        super_admin_query = select(AdminUser).where(AdminUser.role == "super_admin")
        res = await session.execute(super_admin_query)
        existing_super_admin = res.scalar_one_or_none()

        if not existing_super_admin:
            print(f"[Admin] Creating default Super Admin (Telegram ID: {settings.DEFAULT_SUPER_ADMIN_TELEGRAM_ID})...")
            hashed_pwd = hash_password(settings.DEFAULT_SUPER_ADMIN_PASSWORD)
            super_admin = AdminUser(
                telegram_id=settings.DEFAULT_SUPER_ADMIN_TELEGRAM_ID,
                username="master_operator",
                full_name="Bosh Administrator",
                password_hash=hashed_pwd,
                role="super_admin",
                is_active=True
            )
            session.add(super_admin)
            await session.flush()

            # Assign all master permissions
            master_perms = [
                "can_manage_slideshow", "can_manage_rules", "can_manage_onboarding",
                "can_manage_subadmins", "can_view_matches", "can_resolve_disputes",
                "can_view_leaderboard", "can_manage_spin_decoy", "can_manage_bot",
                "can_broadcast", "can_manage_ai", "can_access_secret_room"
            ]
            for p_key in master_perms:
                session.add(AdminPermission(admin_id=super_admin.id, permission_key=p_key, is_enabled=True))
            print("[Admin] Default Super Admin created successfully!")
        else:
            print(f"[Admin] Super Admin already exists (ID: {existing_super_admin.id})")

        # Seed Dev Sub-Admins
        from app.db.session import seed_dev_subadmins
        await seed_dev_subadmins(session)
        print("[Admin] Dev Sub-Admins seeded successfully!")

        # 2. Seed 15 Spin Rewards Secret & Decoy
        spin_secret_query = select(SpinRewardSecret)
        res_secret = await session.execute(spin_secret_query)
        if not res_secret.scalars().first():
            print("[Spin] Seeding 15 Spin Rewards (Secret True RNG + Decoy Matrices)...")
            for r in DEFAULT_15_REWARDS:
                # Secret true weight
                session.add(SpinRewardSecret(
                    slot_index=r["slot"],
                    title=r["title"],
                    reward_type=r["type"],
                    amount=r["amount"],
                    probability_weight=r["real_weight"],
                    daily_max_drop=r["daily_max"],
                    is_active=True,
                    icon_name=r["icon"],
                    color_hex=r["color"]
                ))
                # Decoy fake percentage
                session.add(SpinRewardDecoy(
                    slot_index=r["slot"],
                    title=r["title"],
                    reward_type=r["type"],
                    amount=r["amount"],
                    fake_percentage=r["fake_pct"],
                    icon_name=r["icon"],
                    color_hex=r["color"]
                ))
            print("[Spin] 15 Spin Rewards seeded!")

        # 3. Seed System Settings if not exists
        settings_defaults = {
            "slideshow": [
                {
                    "id": "slide_1",
                    "title": "$5,000 Mukofot Fondi",
                    "badge": "HAFTALIK TURNIR",
                    "reward_text": "SEASON 14 // $5,000 CUP",
                    "description": "Har haftalik reyting yetakchilari va eng ko'p g'alaba qozongan o'yinchilar o'rtasida taqsimlanadi.",
                    "image_url": "https://images.unsplash.com/photo-1542751371-adc38448a05e?q=80&w=1000",
                    "button_text": "JANGGA O'TISH ➔",
                    "button_action": "duel",
                    "is_active": True,
                    "order": 1
                },
                {
                    "id": "slide_2",
                    "title": "M416 & M24 Masters Cup",
                    "badge": "MAXSUS ARENA",
                    "reward_text": "1,000 UC DAILY",
                    "description": "Faqat M416 va M24 ustalari o'rtasida har kungi tezyurar duel janglari.",
                    "image_url": "https://images.unsplash.com/photo-1511512578047-dfb367046420?q=80&w=1000",
                    "button_text": "NAVNAVATGA QO'SHILISH ➔",
                    "button_action": "duel",
                    "is_active": True,
                    "order": 2
                },
                {
                    "id": "slide_3",
                    "title": "Anti-Cheat AI Nazorati",
                    "badge": "100% ADOLAT",
                    "reward_text": "GPT-4o VISION + DEEPSEEK",
                    "description": "Skrinshotlarni tekshiruvchi va natijalarni avtomatik tasdiqlovchi kiber-hakam.",
                    "image_url": "https://images.unsplash.com/photo-1550745165-9bc0b252726f?q=80&w=1000",
                    "button_text": "QOIDALAR BILAN TANISHISH ➔",
                    "button_action": "rules",
                    "is_active": True,
                    "order": 3
                }
            ],
            "system_rules": {
                "rules_uz": "1. 1v1 TDM Warehouse xaritasi\n2. 20 kill yoki 10 daqiqa chegarasi\n3. M416 va M24 standart qurollar ruxsat etiladi\n4. Emulyator (PC) dan o'ynash qat'iyan taqiqlanadi\n5. O'yin yakunida berilgan 4 xonali kod bilan skrinshot yuklanishi shart!",
                "rules_ru": "1. Карта 1v1 TDM Warehouse\n2. Лимит 20 киллов или 10 минут\n3. Разрешено стандартное оружие M416 и M24\n4. Игра с эмулятора строго запрещена\n5. В конце матча необходимо загрузить скриншот с 4-значным кодом!",
                "rules_en": "1. 1v1 TDM Warehouse Map\n2. 20 kills or 10 minutes limit\n3. Standard M416 & M24 allowed\n4. Emulators are strictly prohibited\n5. Mandatory screenshot submission with the 4-digit verification code!"
            },
            "onboarding_questions": [
                {
                    "step": 1,
                    "title_uz": "PUBG Mobile ID raqamingizni kiriting:",
                    "title_ru": "Введите ваш PUBG Mobile ID:",
                    "title_en": "Enter your PUBG Mobile ID:",
                    "field_name": "pubg_id",
                    "options": []
                },
                {
                    "step": 2,
                    "title_uz": "O'yindagi nikneymingiz (In-game name):",
                    "title_ru": "Ваш никнейм в игре (IGN):",
                    "title_en": "Your In-game name (IGN):",
                    "field_name": "in_game_name",
                    "options": []
                },
                {
                    "step": 3,
                    "title_uz": "Qaysi serverda o'ynaysiz?",
                    "title_ru": "На каком сервере играете?",
                    "title_en": "Which server do you play on?",
                    "field_name": "server",
                    "options": [
                        {"label": "Yevropa", "value": "Yevropa"},
                        {"label": "Yaqin Sharq", "value": "Yaqin Sharq"},
                        {"label": "Osiyo", "value": "Osiyo"}
                    ]
                },
                {
                    "step": 4,
                    "title_uz": "Asosiy qurilmangiz?",
                    "title_ru": "Ваше устройство?",
                    "title_en": "Your primary device?",
                    "field_name": "device",
                    "options": [
                        {"label": "Telefon", "value": "Telefon"},
                        {"label": "Planshet / iPad", "value": "Planshet"}
                    ]
                },
                {
                    "step": 5,
                    "title_uz": "Jangovar uslubingiz?",
                    "title_ru": "Ваш стиль игры?",
                    "title_en": "Your play style?",
                    "field_name": "play_style",
                    "options": [
                        {"label": "Assaulter (Hujumchi)", "value": "Assaulter"},
                        {"label": "Sniper (Mergan)", "value": "Sniper"},
                        {"label": "Support (Himoyachi)", "value": "Support"}
                    ]
                }
            ],
            "ai_settings": {
                "deepseek_enabled": True,
                "vision_enabled": True,
                "system_prompt_override": ""
            },
            "maintenance_mode": {
                "is_enabled": False,
                "message": "Texnik ishlar olib borilmoqda. Tez orada qaytamiz!"
            }
        }

        for k, v in settings_defaults.items():
            st_query = select(SystemSetting).where(SystemSetting.key == k)
            res_st = await session.execute(st_query)
            if not res_st.scalar_one_or_none():
                session.add(SystemSetting(
                    key=k,
                    value_json=json.dumps(v, ensure_ascii=False),
                    description=f"System setting for {k}"
                ))

        await session.commit()
        print("[Phase 6] All migrations and default seed data committed successfully!")


if __name__ == "__main__":
    asyncio.run(run_phase6_migration())
