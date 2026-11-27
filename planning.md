# Loyiha Rejasi va Arxitektura Tahlili: PUBG Mobile 1v1 Matchmaking TMA (V2)

Ushbu hujjat yangi talablar (Admin Panel, AI DeepSeek asistentlar, Telegram Menu, Onboarding, GitHub/Render/Supabase infratuzilmasi) bilan to'ldirilgan kengaytirilgan loyiha rejasidir. Loyiha byudjeti mutlaqo $0.

## 1. YANGI TALABLAR TAHLILI VA OPTIMAL YECHIMLAR

| Yangi Talab | Yuzaga Kelishi Mumkin Bo'lgan Xavf/Muammo | Arxitektura Uchun Optimal Yechim |
| :--- | :--- | :--- |
| **Ikkita Admin Panel (Desktop va Mobile)** | Native Desktop (Windows/Mac) va Native Mobile (Android/iOS) alohida yozish $0 byudjetli va yakkaxon dasturchi uchun juda ko'p vaqt (oylar) oladi. Uni qo'llab-quvvatlash qiyin. | **Responsive PWA (Progressive Web App)** Web Admin Panel quriladi (SvelteKit). Bu kompyuterda keng ekranli, to'liq funksiyali Desktop ilova kabi ochiladi, telefonda esa xuddi Mobile App kabi ishlaydi. Vercel'ga tekinga deploy qilinadi. |
| **DeepSeek AI Integratsiyasi (2 ta rol)** | DeepSeek matn (chat) tahlilida juda kuchli, lekin u rasmlardagi 4 xonali anti-cheat kodni o'qiy olmaydi (Vision API kerak). | **Gibrid AI Arxitekturasi:** Matnli suhbatlar (User yordamchisi va Admin maslahatchisi) uchun **DeepSeek API**; Skrinshotlarni tekshirish (Anti-Cheat) uchun esa **Gemini 1.5 Flash Vision API** ishlatiladi. Ikkalasi ham bepul limitga ega. |
| **Render.com ga Deploy qilish** | Render'ning bepul tarifi (Free Tier) 15 daqiqa inaktivlikdan so'ng "uxlab qoladi" (Spin down). Uyg'onishi 50+ soniya oladi. Bu Matchmaking (navbat) tizimini buzadi. | Backend UptimeRobot orqali har 14 daqiqada "ping" qilinib uyg'oq saqlanadi. Ma'lumotlar bazasi **Supabase** ga o'tkaziladi (Supabase uxlamaydi va Render bilan tez ishlaydi). |
| **Foydalanuvchi Onboarding (Savollar)** | Foydalanuvchilarni uzoq savol-javob bilan zeriktirib qo'yish TMA ga kirish konversiyasini tushiradi. | Telegram Bot ichida yoki TMA ilk ochilganda tezkor **5 qadamli interaktiv forma** ko'rsatiladi. Profil avtomatik shakllanadi. |

---

## 2. DASTLABKI ONBOARDING (PROFIL YARATISH) SAVOLLARI
Ishtirokchi tizimga birinchi marta kirganda uning ELO reytingi va profilini shakllantirish uchun quyidagi bazaviy ma'lumotlar so'raladi:

1. **"PUBG Mobile ID raqamingizni kiriting:"** *(Raqamlardan iborat 9-10 xonali kod, o'yinchi haqiqiyligini tekshirish uchun).*
2. **"O'yindagi nikneymingiz (In-game name) qanday?"** *(Jadvalda va raqibga ko'rsatish uchun).*
3. **"Qaysi serverda o'ynaysiz?"** *(Variantlar: Yevropa, Yaqin Sharq, Osiyo - Ping muammosi bo'lmasligi uchun bir serverdagilarni tushirishga harakat qiladi).*
4. **"Asosiy o'ynaydigan qurilmangiz?"** *(Variantlar: Telefon, Planshet/iPad - Adolatli matchmaking uchun, masalan iPad o'yinchilari ustunlikka ega).*
5. **"O'zingizni qaysi yo'nalishda eng kuchli deb bilasiz?"** *(Variantlar: Assaulter (Yaqin masofa), Sniper, Support - Profil estetikasini va yutuq belgilarini shakllantirish uchun).*

---

## 3. TELEGRAM BOT MENYUSI (UI/UX)
Botning asosiy suhbat oynasi (Reply Keyboard va Inline Buttonlar) quyidagicha shakllantiriladi:

*   🎮 **1v1 Arena (Play)** -> *(TMA ni ochadi)*
*   👤 **Mening Profilim** -> *(TMA dagi profil sahifasini ochadi)*
*   🏆 **Global Reyting** -> *(Top o'yinchilar sahifasini ochadi)*
*   🤖 **AI Yordamchi** -> *(Bot ichida DeepSeek orqali o'yinchiga qoidalar, turnirlar va texnik yordam beruvchi chatni ishga tushiradi)*
*   🆘 **Qoidalar va Qo'llanma** -> *(Matnli xabar yoki telegraf link)*

---

## 4. LOYIHANI AMALGA OSHIRISH REJASI (7 BOSQICH)

### Phase 1: Infratuzilma, Supabase va GitHub Setup
*   **1.1** Loyihani Git orqali initsializatsiya qilish va GitHub'ga birinchi pushni amalga oshirish.
*   **1.2** Supabase loyihasini ochish, PostgreSQL ulanish kodlarini (URI) olish.
*   **1.3** Alembic (Migration) orqali Supabase'da jadvallarni yaratish (User, Match, AI_Logs).
*   **1.4** FastAPI skeletini qurish va Render.com da CI/CD (avto-deploy) ni GitHub orqali ulash.

### Phase 2: Telegram Bot, Menu va Onboarding (Core APIs)
*   **2.1** `aiogram` yoki FastAPI Webhook orqali Telegram Botni ulash.
*   **2.2** Bot menyularini (Tugmalar ro'yxati) yaratish.
*   **2.3** TMA ichida (yoki botda) Onboarding 5 ta savolli formani qurish va profilni avto-yaratish.
*   **2.4** TMA `initData` xavfsizlik tekshiruvlarini Backend'da yozish.

### Phase 3: AI Agent Integratsiyasi (DeepSeek + ChatGPT / OpenAI GPT-4o Vision) [YAKUNLANDI]
*   **3.1** **DeepSeek API ulash (Bosh Hakam va Qoidalar Nazoratchisi AI):** Bot ichidagi "AI Yordamchi" tugmasi bosilganda (FSM interaktiv dialog) hamda `/api/v1/ai/chat` REST endpointi orqali ishlovchi rasmiy Bosh Hakam agenti qurildi. U 1v1 TDM qoidalari (Warehouse, 20 kill/10 daqiqa, M416/standart qurollar, emulyator taqiqi, 4 xonali kod)ni qat'iy nazorat qiladi; firibgarlik va soxta natija talablarini rad etadi; so'kinish va toksiklikka qarshi intizomiy ogohlantirish (ban/jarima) beradi; barcha murojaatlarni `AILog` jadvaliga qayd etadi.
*   **3.2** **OpenAI GPT-4o Vision ulash (Anti-Cheat & Natijalarni Tekshirish):** Gemini o'rniga OpenAI Vision modeli ulandi. O'yindan so'ng yuklangan skrinshotlardagi 4 xonali maxsus Anti-Cheat kodini tekshiradi, Host va Guest kill hisoblarini aniqlaydi, soxtalashtirishni fosh qiladi va bazadagi `matches` hamda `ai_logs` jadvallarini avtomatik yangilaydi (`/api/v1/ai/verify-screenshot` va Bot ichida to'g'ridan-to'g'ri rasm qabul qilish orqali).

### Phase 4: Asinxron Matchmaking, 15 Minutlik Taymer va Dispute Tizimi [YAKUNLANDI]
*   **4.1** **Asinxron Navbat va Concurrency Xavfsizligi:** `asyncio.Lock` orqali race condition'larsiz navbat (`MatchmakingQueueManager`). Server (Yevropa/Osiyo/Yaqin Sharq), Device (Telefon/Planshet) va vaqt bo'yicha kengayuvchi ELO filtri orqali bir vaqtda so'rov bergan o'yinchilarni xavfsiz juftlash tizimi qurildi.
*   **4.2** **Tanga tashlash (Coin Flip) va Anti-Cheat Kod:** Juftlik topilgach tasodifiy Host va Guest belgilandi, har bir o'yin uchun unikal 4 xonali kod (`verifier_code`) generatsiya qilindi.
*   **4.3** **15 Minutlik Taymer va Background Sweeper:** Bazada `expires_at` vaqti saqlandi va har 10 soniyada muddati o'tgan o'yinlarni avtomatik yakunlovchi `BackgroundMatchSweeper` lifespanga ulandi. Bir o'yinchi rasm berib ikkinchisi jim tursa g'alaba beriladi, hech kim bermasa o'yin bekor (`expired`) qilinadi.
*   **4.4** **Dual Submission va Dispute Resolution:** Ikkala o'yinchi rasm yuklaganda moslik tekshiriladi (mos kelsa `completed`, zid kelsa `disputed` holatiga o'tkaziladi).
*   **4.5** **AFK Report (No-Show):** Raqib 5 daqiqada kelmasa shikoyat qilish va 2 daqiqalik shoshilinch Telegram ogohlantirish mexanizmi yaratildi.
*   **4.6** **Real-time SSE va Bot Integratsiyasi:** TMA uchun Server-Sent Events (`/api/v1/matchmaking/events/{telegram_id}`) oqimi va Botda faol match skrinshotini qabul qiluvchi handler (`/match` va rasm qabul qilish) ulandi.
*   **4.7** **Render Keep-Alive:** Render uxlab qolmasligi uchun `/ping` endpointi UptimeRobot ga moslashtirildi.

### Phase 5: Svelte TMA (Foydalanuvchi Frontend Ilovasi) [YAKUNLANDI]
*   **5.1** Svelte 5 + Vite + TailwindCSS muhiti qurildi, Stitch.ai "PUBG 1v1 eSports Arena" Tactical HUD dizayn tizimi (Apex Vanguard - Void 950, Bunker 900, Armor 800, Tactical Amber, Combat Red) to'liq moslashtirildi.
*   **5.2** **5 Qadamli Onboarding Slide-forma:** Yangi foydalanuvchidan PUBG Mobile ID, In-game taxallus, Server (Yevropa/Yaqin Sharq/Osiyo), Qurilma (Telefon/Planshet) va Jangovar rol (Assaulter/Sniper/Support) ketma-ket so'ralib, `/api/v1/users/onboarding` orqali profil avtomatik shakllantiriladi.
*   **5.3** **4 Asosiy Sahifa:**
    1. **Asosiy (HQ / Dashboard):** Operator telemetriyasi, jonli ping, onlayn foydalanuvchilar, haftalik chempionat banneri, so'nggi janglar combat logi va tezkor navbatga o'tish tugmasi.
    2. **Duel (Matchmaking & Lobby):** 4-bosqichdagi matchmaking logikasi, navbat radari, 15 minutlik jonli taymer, Host/Guest xona kodi (Room ID & Password) almashinuvi va nusxalash (COPY), 4 xonali Anti-Cheat verifier kod, AI Vision skrinshot yuklash, AFK/Dispute shikoyati.
    3. **Leadership (Reyting / Ranks):** Top 3 taktik podium (#1 Gold Apex, #2 Silver, #3 Bronze) hamda to'liq reyting jadvali (o'rni, avatar, nikneym, o'yinlar, g'alaba/mag'lubiyat, ELO), server filtrlari.
    4. **Profile (Operator Dossier / Intel):** Shaxsiy telemetriya, PUBG ID (bir bosishda nusxalash), qurilma, server, rol, faoliyat statistikasi va "CONFIG INTEL" orqali profilni istalgan vaqtda tahrirlash (Edit) oynasi (`PATCH /api/v1/users/me/{id}`).
*   **5.4** **Doimiy ⚙️ Sozlamalar funksiyasi:** Yuqori o'ng burchakda doimiy ⚙️ tugmasi, Dark/Light rejim almashinuvi, 3 tilli tizim (O'zbekcha / Русский / English), Telegram Haptic tebranish testi va tizim ma'lumotlari.


### Phase 6: Universal Admin Panel (Desktop + Mobile PWA) [YAKUNLANDI]
*   **6.1** **Xavfsizlik va Kriptografik Autentifikatsiya (Dual-Action Stealth Auth):**
    *   `bcrypt` parollash, `JWT (HS256)` tokenlari va Rollarga asoslangan ruxsatlar tizimi (RBAC: `can_manage_slideshow`, `can_manage_rules`, `can_view_matches`, `can_resolve_disputes`, `can_manage_spin_decoy`, `can_manage_bot`, `can_broadcast`).
    *   **Desktop 2FA OTP:** Kompyuter brauzeridan kirilganda Super Adminning shaxsiy Telegram botiga 6 xonali bir martalik tasdiq kodi (OTP) yuboriladi va tasdiqlangach to'liq Desktop boshqaruv ochiladi.
    *   **Sub-Admin Ixcham Rejimi:** Sub-adminlar uchun cheklangan mobil konteyner (kompyuterda ochilgan taqdirda ham mobil emulyatsiyalangan ixcham formatda ishlaydi).
*   **6.2** **5 Ta Asosiy Boshqaruv Sahifasi (Universal Desktop & Mobile UI):**
    1. **Asosiy HQ & Dashboard:** Jonli telemetriya (foydalanuvchilar, o'yinlar, dispute'lar, sub-adminlar), Slideshow bannerlar CRUD, Tizim Protokoli va Qoidalari (3 tilda onlayn muharrir), Onboarding 5 ta savolini boshqarish, Sub-adminlar qo'shish (Telegram ID, avtomatik parol generatsiyasi, ruxsatlar on/off kalitlari, o'chirish va parolni qayta yaratish).
    2. **Duel Hakamligi & Reyting Telemetriyasi:** O'ynalgan barcha matchlar filtrlari (Disputed, Completed, In Progress), ikkita o'yinchi skrinshotlarini yonma-yon kattalashtirib solishtirish va AI xulosasi bilan hakamlik qilish konsoli (`Award Host`, `Award Guest`, `Void Match`, jarima ELO qo'llash), Reyting dinamikasi (24h/7d/30d/Mavsum bo'yicha: 🚀 Ko'tarilganlar, 🔻 Tushganlar, ⚖️ Barqaror, ⏸️ Muallaq/Inaktiv o'yinchilar jadvali).
    3. **Omad Barabani (Decoy Matrix):** Sub-adminlar va standart panel uchun ko'rsatiladigan soxta taqsimot va soxta foizlar ko'rinishi (Read-Only).
    4. **AI & Telegram Bot Boshqaruvi:** DeepSeek Hakam AI va GPT-4o Vision Anti-Cheat larni butun platforma bo'yicha master ON/OFF qilish, Telegram Bot menyu tugmalarini boshqarish, Ommaviy xabarnoma (Broadcast mailing) muharriri (rasm, matn, inline tugma, live preview va fon rejimida tezkor yuborish).
    5. **SECRET STEALTH ROOM (Super Admin Maxfiy Zali):**
       *   Faqat maxfiy kalit so'z (`SECRET_ROOM_KEY`) kiritilgandagina ochiluvchi va oddiy foydalanuvchilar/sub-adminlardan mutlaqo yashirilgan maxfiy platforma.
       *   **Haqiqiy Baraban Ehtimollik Matritsasi (True RNG Matrix):** 15 ta sovg'aning haqiqiy tushish vaznlari (foizlari), kunlik chegaralari (`daily_max_drop`) va yutuqlar algoritmini boshqarish.
       *   **Foydalanuvchilar Intel Bazasi:** Barcha o'yinchilarning to'liq Telegram va o'yin telemetriyasi (Telegram ID, username, ism, PUBG ID, IGN, server, device, ELO, o'yinlar, jarimalar, ban holati) jadvali.
       *   **Streaming Excel (.xlsx) / CSV Eksport:** Render.com ning 512MB RAM chekloviga moslashtirilgan xotirani tejovchi streaming orqali barcha ma'lumotlarni chiroyli formatlangan `.xlsx` yoki `.csv` fayl ko'rinishida bir bosishda yuklab olish.
       *   **Favqulodda Kalit (Kill-Switch):** Butun o'yin matchmaking platformasini bir zumda texnik to'xtatish (Maintenance Mode) ga tushirish yoki qayta ishga tushirish.
*   **6.3** **Telegram Bot Super Admin AI Yordamchisi (Natural Language Control):**
    *   Faqat Super Admin Telegram ID lari uchun faol bo'luvchi DeepSeek Function Calling agenti (`/admin_ai` va tabiiy tildagi buyruqlar).
    *   Tizim statistikasini chiqarish, o'yinchilarni qidirish, bahsli o'yinlarni ko'rsatish.
    *   Xavfli amallar (ban qilish, ELO ayirish/qo'shish) uchun Telegramda 2 bosqichli inline tugmali tasdiqlash kartochkasi (`[✅ Bajarilsin] [❌ Bekor qilish]`).

### Phase 7: Yakuniy Sinov va GitHub Deploy [YAKUNLANDI]
*   **7.1** **Lokal va Integratsion Sinovlar:** Backend xavfsizlik va RBAC testlari (`test_phase6_verification.py`), Frontend Svelte 5 production yig'ilishi (`npm run build`) 100% muvaffaqiyatli sinovdan o'tkazildi.
*   **7.2** **GitHub Release va Repository Setup:** GitHub akkauntda (`RickGrimas`) yangi `Fx-TDM-matchbot` repozitoriysi yaratildi, README.md va .env.example hujjatlari tayyorlandi hamda butun loyiha kodi GitHub'ga muvaffaqiyatli push qilindi.
*   **7.3** **Live Production (Render/Vercel/Supabase):** Render va Vercel CI/CD avtomatik deploy uchun to'liq tayyor holatga keltirildi.

