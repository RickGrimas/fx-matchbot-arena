# 🎮 PUBG Mobile 1v1 Matchmaking TMA (Apex Vanguard)

Telegram Mini App (TMA) va asinxron FastAPI backend asosida qurilgan, $0 byudjetli, to'liq avtomatlashtirilgan PUBG Mobile 1v1 TDM musobaqalar platformasi.

---

## 🚀 Texnologik Stek

- **Backend:** FastAPI (Python 3.12, Asinxron), SQLAlchemy 2.0, asyncpg, Pydantic v2, Alembic
- **Database:** Supabase PostgreSQL (Cloud Database)
- **AI Integratsiyasi:** 
  - **DeepSeek V3:** Bosh Hakam va qoidalar nazoratchisi AI (`/api/v1/ai/chat`, Telegram Bot)
  - **OpenAI GPT-4o Vision:** 4 xonali anti-cheat kod va kill hisobini tekshiruvchi OCR Vision modeli (`/api/v1/ai/verify-screenshot`)
- **Telegram Bot:** aiogram 3.x (FSM, 3 tilda lokalizatsiya: UZ, RU, EN, WebApp integratsiyasi)
- **Frontend (TMA & Admin):** Svelte 5, Vite, Tailwind CSS, Stitch.ai "PUBG 1v1 eSports Arena" Tactical HUD dizayn tizimi
- **Xavfsizlik & Boshqaruv:** Dual-action stealth autentifikatsiya, Desktop 2FA OTP, 7 xil RBAC huquqlari, Secret Room (True RNG matrix va 512MB RAM tejamkor streaming Excel eksport)

---

## 📂 Loyiha Strukturasi

```
Fx TDM matchbot/
├── backend/
│   ├── alembic/              # Ma'lumotlar bazasi migratsiyalari
│   ├── app/
│   │   ├── api/v1/           # REST API va SSE endpointlari
│   │   │   └── endpoints/    # users, matchmaking, ai, admin, secret_room, spin
│   │   ├── bot/              # aiogram 3 Telegram bot (menyu, hakam, superadmin)
│   │   ├── core/             # Konfiguratsiya va xavfsizlik (JWT, bcrypt, RBAC)
│   │   ├── db/               # Supabase PostgreSQL asinxron sessiyasi
│   │   ├── models/           # SQLAlchemy ORM modellari
│   │   ├── schemas/          # Pydantic validatsiya sxemalari
│   │   └── services/         # Matchmaking queue, sweeper, SSE, AI, Excel export
│   ├── tests/                # Avtomatlashtirilgan testlar
│   ├── requirements.txt      # Python kutubxonalari
│   └── test_phase6_verification.py # To'liq Phase 6 integratsiya testi
├── frontend/
│   ├── src/
│   │   ├── admin/            # Universal Desktop + Mobile Admin Panel
│   │   │   ├── pages/        # Dashboard, Matches, Bot, Spin Decoy, Secret Room
│   │   │   └── components/   # Sidebar, BottomNav, LoginModal
│   │   ├── api/              # Backend bilan bog'lanuvchi Axios clientlari
│   │   ├── components/       # Header, BottomNav, Onboarding, Settings
│   │   ├── pages/            # HQ Dashboard, Duel Lobby, Leaderboard, Profile, Spin
│   │   └── stores/           # Svelte reaktiv holat menejerlari
│   ├── package.json
│   └── vite.config.js
└── planning.md               # Loyihaning to'liq 7 bosqichli texnik reja hujjati
```

---

## ⚙️ Mahalliy Ishga Tushirish (Local Setup)

### 1. Backend sozlash

```bash
cd backend
python -m venv venv
.\venv\Scripts\activate  # Windows

pip install -r requirements.txt
cp .env.example .env     # .env faylini ochib kalitlarni kiriting

# Bazani ishga tushirish (Alembic)
alembic upgrade head

# FastAPI serverni ishga tushirish
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

# Telegram Botni ishga tushirish (alohida terminalda)
python run_bot.py
```

### 2. Frontend sozlash

```bash
cd frontend
npm install
cp .env.example .env     # Backend URL sozlamalari
npm run dev              # Dev server (http://localhost:5173)
npm run build            # Production build
```

---

## 🔒 Maxfiy Admin Zali (Secret Stealth Room)

Super Admin uchun mutlaqo yashirilgan maxfiy boshqaruv zali:
- Maxfiy parol (`SECRET_ROOM_KEY`) kiritilganda ochiladi.
- 15 sektorli True RNG omad barabani matritsasi va kunlik limitlar.
- O'yinchilarning to'liq intel bazasini xotiraga tejamkor Streaming Excel (`.xlsx`) formatida yuklab olish.
- Favqulodda to'xtatish (Kill-Switch / Maintenance Mode).

---

## 🛡️ Litsenziya

Loyiha shaxsiy eSports va musobaqalar uchun ishlab chiqilgan. Mualliflik huquqlari himoyalangan.
