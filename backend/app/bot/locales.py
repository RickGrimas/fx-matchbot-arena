"""
Localization strings for Uzbek (uz), Russian (ru), and English (en).
FX ARENA (V2 Ecosystem: 3D Tapper, Mystery Grid Gacha, Lucky Wheel & Missions)
"""

LOCALES = {
    "uz": {
        # Navigation & Buttons
        "btn_play": "🎮 FX ARENA (Mini App)",
        "btn_share_contact": "📱 Telefon raqamni yuborish",
        "btn_profile": "👤 Mening Profilim",
        "btn_leaderboard": "🏆 Global Reyting",
        "btn_ai_assistant": "🤖 AI Murabbiy",
        "btn_feedback": "📨 Shikoyat & Takliflar",
        "btn_settings": "⚙️ Sozlamalar",
        "btn_rules": "📖 Qoidalar va Qo'llanma",
        "btn_language": "🌐 Tilni tanlash",
        "btn_back": "⬅️ Ortga",
        
        # Languages
        "lang_uz": "🇺🇿 O'zbekcha",
        "lang_ru": "🇷🇺 Русский",
        "lang_en": "🇬🇧 English",
        
        # Messages
        "welcome": (
            "👋 **FX ARENA — PUBG Mobile Gamifikatsiyalashgan TMA Ekosistemasiga xush kelibsiz!**\n\n"
            "🎮 **Bizning platformada siz:**\n"
            "🪙 **3D Tanga (Tap-to-Earn)** orqali FX Coins tangalarini to'plashingiz,\n"
            "🎁 **Omad barabanini** aylantirib UC, bonus spinlar va sovg'a sandiqlarini yutib olishingiz,\n"
            "🎴 **25-talik Sirli Kartalar (Mystery Grid)** ochib noyob 3D golografik kolleksiyani yig'ishingiz,\n"
            "📋 **Kunlik missiyalar va topshiriqlarni** bajarib qo'shimcha sovg'alar olishingiz mumkin!\n\n"
            "🚀 O'yinni boshlash uchun pastdagi **🎮 FX ARENA** tugmasini bosing!"
        ),
        "request_contact_prompt": (
            "👋 **FX ARENA — Telegram Mini App ekosistemasiga xush kelibsiz!**\n\n"
            "🎮 Platformadan to'liq foydalanish, profilingizni shakllantirish va sovg'alarni yutib olish uchun "
            "telefon raqamingizni tasdiqlang.\n\n"
            "👇 **Iltimos, pastdagi '📱 Telefon raqamni yuborish' tugmasini bosing:**"
        ),
        "contact_registered_success": (
            "🎉 **Tabriklaymiz! Telefon raqamingiz muvaffaqiyatli tasdiqlandi:** `{phone}`\n\n"
            "🚀 Endi siz FX ARENA tizimidan to'liq foydalanishingiz mumkin! "
            "Pastdagi **🎮 FX ARENA** tugmasini bosing va profilingizni faollashtiring!"
        ),
        "fake_contact_error": (
            "⚠️ **Xatolik!** Faqat o'zingizga tegishli telefon raqamingizni yuborishingiz kerak.\n\n"
            "Iltimos, pastdagi **'📱 Telefon raqamni yuborish'** tugmasini bosing."
        ),
        "manual_phone_notice": (
            "ℹ️ Telefon raqamni qo'lda yozmasdan, iltimos, pastdagi **'📱 Telefon raqamni yuborish'** tugmasini bosing."
        ),
        "main_menu_prompt": "👇 Kerakli bo'limni tanlang:",
        "settings_menu": "⚙️ **Sozlamalar bo'limi:**\n\nTilni o'zgartirish uchun tugmani bosing:",
        "select_language": "🌐 **Iltimos, o'zingizga qulay tilni tanlang:**",
        "language_changed": "✅ **Til muvaffaqiyatli o'zgartirildi!**",
        "back_to_main": "🏠 **Bosh menyuga qaytdingiz.**",
        
        # Sections
        "profile_registered": (
            "👤 **Sizning Profilingiz:**\n\n"
            "📱 Telefon: `{phone_number}`\n"
            "🆔 PUBG ID: `{pubg_id}`\n"
            "🎮 Nikneyim: `{in_game_name}`\n"
            "🌐 Server: {server}\n"
            "📱 Qurilma: {device}\n"
            "⚔️ Uslub: {play_style}\n"
            "🪙 FX Tangalar: **{coins} FXC**\n"
            "⚡ Energiya: **{energy} / 3000**\n"
            "🎁 Bonus Spinlar: **{bonus_spins} ta**\n"
            "👥 Taklif qilingan do'stlar: **{referrals_count} nafar**"
        ),
        "profile_not_registered": (
            "👤 **Profil hali to'liq to'ldirilmagan!**\n\n"
            "Tizimdan to'liq foydalanish va sovrinlar yutish uchun **🎮 FX ARENA** "
            "tugmasini bosib, Mini App orqali profilingizni sozlang."
        ),
        "leaderboard_info": (
            "🏆 **Global Reyting (FX Coins & Kartalar)**\n\n"
            "Top o'yinchilar ro'yxati, FX Coins va yig'ilgan noyob kartalar reytingini "
            "ko'rish uchun **🎮 FX ARENA** Mini App ilovasiga kiring!"
        ),
        "ai_assistant_info": (
            "🤖 **DeepSeek AI Taktik Murabbiy**\n\n"
            "PUBG Mobile sozlamalari, sezgirlik (sensitivity), giroskop, qurol tanlash "
            "yoki FX ARENA o'yin ekotizimi bo'yicha savollaringizni bering!\n\n"
            "Savolingizni yozib qoldiring:"
        ),
        "rules_guide": (
            "📖 **FX ARENA Qoidalari va Qo'llanma:**\n\n"
            "1. **3D Tanga (Tap-to-Earn):** Tanga ustiga bosib FX Coins ishlang. Energiya tugasa, u avtomatik ravishda tiklanadi.\n"
            "2. **Omad Barabani (Lucky Spin):** Har kuni bepul spinlar va bonus imkoniyatlar orqali UC, vaucherlar va sandiqlarni yuting.\n"
            "3. **25-talik Gacha Kartalari (Mystery Grid):** 5x5 sirli katakchalardan noyob golografik PUBG kartalarini oching.\n"
            "4. **Vazifalar (Missions):** Kunlik ijtimoiy topshiriqlarni bajaring va AI tekshiruvidan o'tib sovg'alarga ega bo'ling.\n\n"
            "Bosh menyuga qaytish uchun **⬅️ Ortga** tugmasini bosing."
        )
    },
    
    "ru": {
        # Navigation & Buttons
        "btn_play": "🎮 FX ARENA (Игра)",
        "btn_share_contact": "📱 Поделиться контактом",
        "btn_profile": "👤 Мой Профиль",
        "btn_leaderboard": "🏆 Глобальный Рейтинг",
        "btn_ai_assistant": "🤖 AI Тренер",
        "btn_feedback": "📨 Жалобы & Предложения",
        "btn_settings": "⚙️ Настройки",
        "btn_rules": "📖 Правила и Инструкция",
        "btn_language": "🌐 Выбор языка",
        "btn_back": "⬅️ Назад",
        
        # Languages
        "lang_uz": "🇺🇿 O'zbekcha",
        "lang_ru": "🇷🇺 Русский",
        "lang_en": "🇬🇧 English",
        
        # Messages
        "welcome": (
            "👋 **Добро пожаловать в игровую экосистему FX ARENA!**\n\n"
            "🎮 **В нашей экосистеме вы можете:**\n"
            "🪙 Добывать FX Coins с помощью **3D Tap-to-Earn монеты**,\n"
            "🎁 Крутить **Колесо Фортуны** и выигрывать UC, бонусные спины и кейсы,\n"
            "🎴 Открывать **25 карт Mystery Grid** и собирать голографическую коллекцию,\n"
            "📋 Выполнять **ежедневные миссии** и получать щедрые награды!\n\n"
            "🚀 Нажмите **🎮 FX ARENA** ниже, чтобы открыть Mini App!"
        ),
        "request_contact_prompt": (
            "👋 **Добро пожаловать в игровую экосистему FX ARENA!**\n\n"
            "🎮 Для полноценного доступа, создания игрового профиля и получения наград, "
            "пожалуйста, подтвердите ваш номер телефона.\n\n"
            "👇 **Нажмите кнопку '📱 Поделиться контактом' ниже:**"
        ),
        "contact_registered_success": (
            "🎉 **Поздравляем! Ваш номер успешно подтверждён:** `{phone}`\n\n"
            "🚀 Теперь вам доступен полный функционал FX ARENA! "
            "Нажмите **🎮 FX ARENA** ниже и начните игру!"
        ),
        "fake_contact_error": (
            "⚠️ **Ошибка!** Необходимо отправить свой собственный контактный номер.\n\n"
            "Пожалуйста, нажмите кнопку **'📱 Поделиться контактом'** ниже."
        ),
        "manual_phone_notice": (
            "ℹ️ Пожалуйста, не пишите номер вручную, а нажмите кнопку **'📱 Поделиться контактом'** ниже."
        ),
        "main_menu_prompt": "👇 Выберите нужный раздел:",
        "settings_menu": "⚙️ **Раздел Настроек:**\n\nНажмите кнопку ниже для смены языка:",
        "select_language": "🌐 **Пожалуйста, выберите удобный для вас язык:**",
        "language_changed": "✅ **Язык успешно изменён!**",
        "back_to_main": "🏠 **Вы вернулись в Главное Меню.**",
        
        # Sections
        "profile_registered": (
            "👤 **Ваш Профиль:**\n\n"
            "📱 Телефон: `{phone_number}`\n"
            "🆔 PUBG ID: `{pubg_id}`\n"
            "🎮 Никнейм: `{in_game_name}`\n"
            "🌐 Сервер: {server}\n"
            "📱 Устройство: {device}\n"
            "⚔️ Стиль: {play_style}\n"
            "🪙 FX Монеты: **{coins} FXC**\n"
            "⚡ Энергия: **{energy} / 3000**\n"
            "🎁 Бонусные Спины: **{bonus_spins}**\n"
            "👥 Приглашено друзей: **{referrals_count}**"
        ),
        "profile_not_registered": (
            "👤 **Профиль ещё не заполнен!**\n\n"
            "Нажмите **🎮 FX ARENA** и настройте профиль в Mini App."
        ),
        "leaderboard_info": (
            "🏆 **Глобальный Рейтинг (Монеты и Карты)**\n\n"
            "Откройте **🎮 FX ARENA** Mini App, чтобы увидеть топ лидеров по монетам и картам!"
        ),
        "ai_assistant_info": (
            "🤖 **DeepSeek AI Тактический Тренер**\n\n"
            "Задайте любой вопрос по PUBG Mobile: настройки чувствительности, "
            "гироскопа, тактика ближнего боя или экосистема FX ARENA!\n\n"
            "Напишите ваш вопрос:"
        ),
        "rules_guide": (
            "📖 **Правила и Руководство FX ARENA:**\n\n"
            "1. **3D Таппер (Tap-to-Earn):** Тапайте по монете и зарабатывайте FX Coins. Энергия восстанавливается автоматически.\n"
            "2. **Колесо Фортуны (Lucky Spin):** Вращайте барабан ежедневно и выигрывайте UC, ваучеры и спины.\n"
            "3. **Сетка 25 Карт (Mystery Grid):** Открывайте ячейки и собирайте коллекцию из 25 карт 5 уровней редкости.\n"
            "4. **Миссии и Задания:** Выполняйте социальные задания с мгновенной AI проверкой скриншотов.\n\n"
            "Нажмите **⬅️ Назад** для возврата в главное меню."
        )
    },
    
    "en": {
        # Navigation & Buttons
        "btn_play": "🎮 FX ARENA (Play)",
        "btn_share_contact": "📱 Share Contact",
        "btn_profile": "👤 My Profile",
        "btn_leaderboard": "🏆 Global Leaderboard",
        "btn_ai_assistant": "🤖 AI Tactical Coach",
        "btn_feedback": "📨 Feedback & Support",
        "btn_settings": "⚙️ Settings",
        "btn_rules": "📖 Rules & Guide",
        "btn_language": "🌐 Select Language",
        "btn_back": "⬅️ Back",
        
        # Languages
        "lang_uz": "🇺🇿 O'zbekcha",
        "lang_ru": "🇷🇺 Русский",
        "lang_en": "🇬🇧 English",
        
        # Messages
        "welcome": (
            "👋 **Welcome to FX ARENA — PUBG Mobile TMA Ecosystem!**\n\n"
            "🎮 **In this ecosystem you can:**\n"
            "🪙 Earn FX Coins using real-time **3D Tap-to-Earn coin**,\n"
            "🎁 Spin the **Lucky Wheel** to win UC vouchers, bonus spins and crates,\n"
            "🎴 Unbox the **25 Mystery Grid cards** and collect holographic PUBG cards,\n"
            "📋 Complete **daily missions** verified by AI to claim rewards!\n\n"
            "🚀 Click **🎮 FX ARENA** below to launch the Mini App!"
        ),
        "request_contact_prompt": (
            "👋 **Welcome to FX ARENA — Telegram Mini App Ecosystem!**\n\n"
            "🎮 To unlock all game features, set up your player profile, and win rewards, "
            "please verify your phone number.\n\n"
            "👇 **Tap the '📱 Share Contact' button below:**"
        ),
        "contact_registered_success": (
            "🎉 **Congratulations! Your phone number is verified:** `{phone}`\n\n"
            "🚀 You now have full access to FX ARENA! "
            "Tap **🎮 FX ARENA** below to start playing!"
        ),
        "fake_contact_error": (
            "⚠️ **Error!** You must send your own contact number.\n\n"
            "Please tap the **'📱 Share Contact'** button below."
        ),
        "manual_phone_notice": (
            "ℹ️ Please do not type your number manually; tap the **'📱 Share Contact'** button below."
        ),
        "main_menu_prompt": "👇 Select an option from the menu below:",
        "settings_menu": "⚙️ **Settings Menu:**\n\nClick below to change language:",
        "select_language": "🌐 **Please select your preferred language:**",
        "language_changed": "✅ **Language changed successfully!**",
        "back_to_main": "🏠 **Returned to Main Menu.**",
        
        # Sections
        "profile_registered": (
            "👤 **Your Profile:**\n\n"
            "📱 Phone: `{phone_number}`\n"
            "🆔 PUBG ID: `{pubg_id}`\n"
            "🎮 In-Game Name: `{in_game_name}`\n"
            "🌐 Server: {server}\n"
            "📱 Device: {device}\n"
            "⚔️ Style: {play_style}\n"
            "🪙 FX Coins: **{coins} FXC**\n"
            "⚡ Energy: **{energy} / 3000**\n"
            "🎁 Bonus Spins: **{bonus_spins}**\n"
            "👥 Invited Friends: **{referrals_count}**"
        ),
        "profile_not_registered": (
            "👤 **Profile not completed yet!**\n\n"
            "Click **🎮 FX ARENA** to open the Mini App and complete registration."
        ),
        "leaderboard_info": (
            "🏆 **Global Leaderboard**\n\n"
            "Open the **🎮 FX ARENA** Mini App to view current top players by FX Coins and cards!"
        ),
        "ai_assistant_info": (
            "🤖 **DeepSeek AI Tactical Coach**\n\n"
            "Ask questions about PUBG Mobile: gyro, sensitivity, spray control, "
            "close-range combat or FX ARENA rewards!\n\n"
            "Type your question below:"
        ),
        "rules_guide": (
            "📖 **FX ARENA Rules & Guide:**\n\n"
            "1. **3D Tapper (Tap-to-Earn):** Tap the 3D coin to mine FX Coins. Energy recharges smoothly.\n"
            "2. **Lucky Spin:** Spin daily to win UC, vouchers, extra spins and crates.\n"
            "3. **25 Mystery Grid Cards:** Unbox mystery tiles to collect 5-tier holographic cards.\n"
            "4. **Missions:** Complete daily tasks with AI screenshot verification for bonus rewards.\n\n"
            "Click **⬅️ Back** to return to the main menu."
        )
    }
}


def get_text(key: str, lang: str = "uz", **kwargs) -> str:
    """Retrieve localized string with fallback to Uzbek."""
    lang_dict = LOCALES.get(lang, LOCALES["uz"])
    text = lang_dict.get(key, LOCALES["uz"].get(key, f"[{key}]"))
    if kwargs:
        try:
            return text.format(**kwargs)
        except Exception:
            return text
    return text
