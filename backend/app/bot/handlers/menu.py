import html
import logging
import urllib.parse
from aiogram import Router, F
from aiogram.filters import Filter, Command
from aiogram.types import Message, InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from sqlalchemy import select, func, or_, and_

from app.bot.utils import get_user_language, get_or_create_user
from app.bot.locales import get_text, LOCALES
from app.bot.keyboards import get_main_keyboard, async_get_main_keyboard, get_back_keyboard
from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.models.match import Match
from app.services.bot_menu_service import bot_menu_service, clean_url
from app.services.referral_service import referral_service
from app.core.config import settings

logger = logging.getLogger("fxtdm.menu")
router = Router()


class ActionFilter(Filter):
    """Aiogram 3 standard filter that resolves user message against dynamic bot menu actions."""
    def __init__(self, action_name: str):
        self.action_name = action_name

    async def __call__(self, message: Message) -> bool:
        if not message.text:
            return False
        action, _ = bot_menu_service.match_action(message.text)
        return action == self.action_name


# Match Profile button across languages
PROFILE_BUTTON_TEXTS = [
    LOCALES["uz"]["btn_profile"],
    LOCALES["ru"]["btn_profile"],
    LOCALES["en"]["btn_profile"],
    "👤 Mening Profilim", "👤 Мой Профиль", "👤 My Profile",
    "Mening Profilim", "Мой Профиль", "My Profile"
]

# Match Leaderboard button across languages & emoji variants
LEADERBOARD_BUTTON_TEXTS = [
    LOCALES["uz"]["btn_leaderboard"],
    LOCALES["ru"]["btn_leaderboard"],
    LOCALES["en"]["btn_leaderboard"],
    "🏆 Global Reyting", "🏆 Глобальный Рейтинг", "🏆 Global Leaderboard",
    "🏆️ Global Reyting", "🏆️ Глобальный Рейтинг", "🏆️ Global Leaderboard",
    "Global Reyting", "Глобальный Рейтинг", "Global Leaderboard",
    "Reyting", "Рейтинг", "Leaderboard"
]

# Match Rules button across languages
RULES_BUTTON_TEXTS = [
    LOCALES["uz"]["btn_rules"],
    LOCALES["ru"]["btn_rules"],
    LOCALES["en"]["btn_rules"],
    "🆘 Qoidalar va Qo'llanma", "🆘 Правила и Инструкция", "🆘 Rules & Guide",
    "📖 Qoidalar va Qo'llanma", "📖 Правила и Инструкция", "📖 Rules & Guide",
    "📖 Qoidalar va Qo'llan", "📖 Правила и Инструкци"
]

# Play / Arena text triggers
PLAY_BUTTON_TEXTS = [
    "🎮 FX ARENA (Mini App)", "🎮 FX ARENA (Игра)", "🎮 FX ARENA (Play)",
    "🎮 FX ARENA", "FX ARENA", "🎮 1v1 Arena (Play)", "🎮 1v1 Арена (Игра)",
    "🎮 1v1 Arena", "1v1 Arena", "O'ynash", "Играть", "Play"
]


ARENA_BUTTON_TEXTS = [
    "⚔️ TDM Arena (1v1 Match & ELO)", "⚔️ TDM Arena (1v1 Matchlar)", "⚔️ TDM Арена (1v1 Дуэли & ELO)",
    "⚔️ TDM Arena (1v1 Matches & ELO)", "⚔️ TDM Arena", "TDM Arena", "1v1 Arena", "Duel", "Duellar"
]


@router.message(ActionFilter("arena"))
@router.message(F.text.func(lambda t: bot_menu_service.match_action(t)[0] == "arena"))
@router.message(F.text.in_(ARENA_BUTTON_TEXTS))
@router.message(Command("arena"))
async def handle_arena_menu(message: Message):
    """Display 1v1 TDM Arena dashboard, active match status, and ELO ratings."""
    async with AsyncSessionLocal() as session:
        res_u = await session.execute(select(User).where(User.telegram_id == message.from_user.id))
        user = res_u.scalar_one_or_none()

        active_match = None
        if user:
            stmt_m = select(Match).where(
                or_(Match.host_id == user.id, Match.guest_id == user.id),
                Match.status.in_(["lobby", "in_progress", "verifying"])
            ).order_by(Match.id.desc())
            res_m = await session.execute(stmt_m)
            active_match = res_m.scalar_one_or_none()

    lang = user.language if user and user.language else "uz"
    play_url = bot_menu_service.get_play_url()
    arena_url = f"{play_url}#duel"

    elo = round(float(user.elo_rating or 0.0), 1) if user else 0.0
    matches = int(user.matches_played or 0) if user else 0
    wins = int(user.wins or 0) if user else 0
    losses = int(user.losses or 0) if user else 0
    win_rate = round((wins / matches * 100), 1) if matches > 0 else 0.0
    m416_elo = round(float(user.m416_elo or 0.0), 1) if user else 0.0
    m24_elo = round(float(user.m24_elo or 0.0), 1) if user else 0.0

    if active_match:
        from app.services.matchmaking_service import matchmaking_service
        detail = await matchmaking_service.get_match_detail(active_match.id, message.from_user.id)
        rem_mins = (detail.remaining_seconds or 0) // 60 if detail else 0
        rem_secs = (detail.remaining_seconds or 0) % 60 if detail else 0
        opp_name = (detail.guest.in_game_name if detail.your_role == "host" else detail.host.in_game_name) if detail and detail.guest else "Kutilmoqda..."

        text = (
            f"⚔️ **TDM ARENA — SIZDA FAOL MATCH #{active_match.id} BOR!**\n\n"
            f"📌 **Holat:** `{active_match.status.upper()}`\n"
            f"👤 **Raqib:** {opp_name}\n"
            f"🏠 **Xona (Room ID):** `{active_match.room_code or 'Kutilmoqda...'}`\n"
            f"⏳ **Qolgan vaqt:** {rem_mins} daqiqa {rem_secs} soniya\n\n"
            f"📸 **O'yin tugagach, yakuniy natija skrinshotini to'g'ridan-to'g'ri ushbu botga rasm qilib yuboring!** AI avtomatik tekshirib ball beradi."
        )
        inline_kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🎮 Arenaga Kirish (Live)", web_app=WebAppInfo(url=arena_url))],
            [InlineKeyboardButton(text="🔍 Match Tafsilotlari", callback_data=f"match_detail_{active_match.id}")],
            [InlineKeyboardButton(text="🤖 AI Murabbiy", callback_data="open_ai_coach")]
        ])
    else:
        text = (
            f"⚔️ **TDM ARENA — 1v1 KIBERSPORT MAYDONI**\n\n"
            f"Bu yerda siz PUBG Mobile Warehouse xonalarida real raqiblar bilan 1v1 jang qilasiz, "
            f"ELO reytingingizni ko'tarasiz va kiber-hakam AI nazorati ostida g'alaba qozonasiz!\n\n"
            f"📊 **Sizning Reyting Statistikalaringiz:**\n"
            f"🎖️ **Umumiy ELO:** `{elo}` Ball\n"
            f"🎯 **M416 ELO:** `{m416_elo}` Ball | **M24 ELO:** `{m24_elo}` Ball\n"
            f"🎮 **O'yinlar:** {matches} ta | 🏆 **G'alabalar:** {wins} ta ({win_rate}%)\n\n"
            f"🚀 **Raqib qidirish yoki xona ochish uchun pastdagi tugmani bosing!**"
        )
        inline_kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="⚔️ 1v1 Arenaga Kirish (Play)", web_app=WebAppInfo(url=arena_url))],
            [InlineKeyboardButton(text="🤖 AI Murabbiy Maslahati", callback_data="open_ai_coach")],
            [InlineKeyboardButton(text="🏆 Global ELO Reyting", callback_data="open_leaderboard")]
        ])

    await message.answer(text, reply_markup=inline_kb, parse_mode="Markdown")


@router.message(ActionFilter("profile"))
@router.message(F.text.func(lambda t: bot_menu_service.match_action(t)[0] == "profile"))
@router.message(F.text.in_(PROFILE_BUTTON_TEXTS))
async def handle_profile(message: Message):
    """Display user profile or prompt to complete onboarding via Mini App."""
    async with AsyncSessionLocal() as session:
        result = await session.execute(
            select(User).where(User.telegram_id == message.from_user.id)
        )
        user = result.scalar_one_or_none()
        
    lang = user.language if user and user.language else "uz"
    from app.services.mandatory_subscription_service import mandatory_sub_service
    is_super = mandatory_sub_service.is_super_admin_sync(message.from_user.id) or await mandatory_sub_service.is_super_admin(message.from_user.id)
    if not is_super and (not user or not user.phone_number):
        from app.bot.keyboards import get_contact_request_keyboard
        prompt_text = get_text("request_contact_prompt", lang)
        await message.answer(prompt_text, reply_markup=get_contact_request_keyboard(lang), parse_mode="Markdown")
        return

    main_kb = await async_get_main_keyboard(lang, telegram_id=message.from_user.id)
    play_url = bot_menu_service.get_play_url()
    
    inline_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📱 Profilni Mini Appda Ko'rish", web_app=WebAppInfo(url=play_url))]
    ])
    
    if user and user.pubg_id and user.in_game_name:
        text = get_text(
            "profile_registered",
            lang=lang,
            phone_number=user.phone_number or ("👑 Super Admin" if is_super else "Mavjud emas"),
            pubg_id=user.pubg_id,
            in_game_name=user.in_game_name,
            server=user.server or "Global",
            device=user.device or "Mobile",
            play_style=user.play_style or "Assaulter",
            coins=f"{int(user.coins or 0):,}",
            energy=int(user.energy if user.energy is not None else 3000),
            bonus_spins=int(user.bonus_spins or 0),
            referrals_count=int(user.referrals_count or 0)
        )
    else:
        text = get_text("profile_not_registered", lang)
        
    await message.answer(text, reply_markup=inline_kb, parse_mode="Markdown")


LEADERBOARD_I18N = {
    "uz": {
        "title": "🏆 <b>GLOBAL REYTING — FX COINS TOP-10</b>",
        "empty_title": "🏆 <b>GLOBAL REYTING — FX ARENA</b>",
        "empty_desc": (
            "ℹ️ <b>Yangi musobaqa reytingi shakllanish bosqichida!</b>\n\n"
            "Hozircha reyting jadvalida faol tanga to'plagan o'yinchilar mavjud emas.\n"
            "3D Tanga bosib birinchi bo'lib reyting cho'qqisini egallang! 🚀"
        ),
        "total_players": "👥 <i>Jami ro'yxatdan o'tganlar: {total} nafar</i>",
        "you_label": "👈 (Siz)",
        "your_status_header": "━━━━━━━━━━━━━━━━━━━━━\n👤 <b>Sizning Natijangiz:</b>",
        "your_rank": "📍 O'rningiz: <b>#{rank}</b> (Jami {total} nafar o'yinchi orasida)",
        "your_elo": "🪙 Balansingiz: <code>{elo}</code> FXC",
        "pts_unit": "FXC",
        "diff_needed": "🎯 Top-10 ga kirish uchun sizga yana <b>+{diff}</b> FXC yetishmayapti!",
        "diff_tied": "🎯 10-o'rin bilan tangalaringiz teng! Yana bir necha tap sizni Top-10 ga olib chiqadi! 🚀",
        "not_registered": "━━━━━━━━━━━━━━━━━━━━━\n👤 <b>Sizning holatingiz:</b> Siz hali ro'yxatdan o'tmagansiz. Mini Appga kirib tanga to'plang va reytingda o'z o'rningizga ega bo'ling!",
        "open_miniapp_btn": "🏆 To'liq Reytingni Ochish (Mini App)",
        "play_btn": "🎮 FX ARENAga Kirish"
    },
    "ru": {
        "title": "🏆 <b>ГЛОБАЛЬНЫЙ РЕЙТИНГ — ТОП-10 ПО FX COINS</b>",
        "empty_title": "🏆 <b>ГЛОБАЛЬНЫЙ РЕЙТИНГ — FX ARENA</b>",
        "empty_desc": (
            "ℹ️ <b>Таблица рейтинга нового сезона формируется!</b>\n\n"
            "На данный момент в таблице пока нет активных игроков с монетами.\n"
            "Тапайте монету и станьте лидером рейтинга первым! 🚀"
        ),
        "total_players": "👥 <i>Всего зарегистрировано: {total}</i>",
        "you_label": "👈 (Вы)",
        "your_status_header": "━━━━━━━━━━━━━━━━━━━━━\n👤 <b>Ваш Результат:</b>",
        "your_rank": "📍 Ваше место: <b>#{rank}</b> (Среди {total} игроков)",
        "your_elo": "🪙 Ваш баланс: <code>{elo}</code> FXC",
        "pts_unit": "FXC",
        "diff_needed": "🎯 До попадания в ТОП-10 вам не хватает: <b>+{diff}</b> FXC!",
        "diff_tied": "🎯 Ваши монеты равны 10-му месту! Следующие тапы выведут вас в ТОП-10! 🚀",
        "not_registered": "━━━━━━━━━━━━━━━━━━━━━\n👤 <b>Ваш статус:</b> Вы ещё не зарегистрированы. Войдите в Mini App, чтобы занять своё место в рейтинге!",
        "open_miniapp_btn": "🏆 Открыть Полный Рейтинг (Mini App)",
        "play_btn": "🎮 Войти в FX ARENA"
    },
    "en": {
        "title": "🏆 <b>GLOBAL LEADERBOARD — TOP-10 FX COINS</b>",
        "empty_title": "🏆 <b>GLOBAL LEADERBOARD — FX ARENA</b>",
        "empty_desc": (
            "ℹ️ <b>Season leaderboard is currently forming!</b>\n\n"
            "There are no ranked players with active coins yet.\n"
            "Tap the 3D coin and conquer the leaderboard first! 🚀"
        ),
        "total_players": "👥 <i>Total registered: {total}</i>",
        "you_label": "👈 (You)",
        "your_status_header": "━━━━━━━━━━━━━━━━━━━━━\n👤 <b>Your Standing:</b>",
        "your_rank": "📍 Your rank: <b>#{rank}</b> (Out of {total} players)",
        "your_elo": "🪙 Your balance: <code>{elo}</code> FXC",
        "pts_unit": "FXC",
        "diff_needed": "🎯 You need <b>+{diff}</b> more FXC to enter Top-10!",
        "diff_tied": "🎯 Tied with 10th place! A few more taps will promote you into Top-10! 🚀",
        "not_registered": "━━━━━━━━━━━━━━━━━━━━━\n👤 <b>Your standing:</b> You are not registered yet. Open the Mini App to get on the leaderboard!",
        "open_miniapp_btn": "🏆 Open Leaderboard (Mini App)",
        "play_btn": "🎮 Enter FX ARENA"
    }
}


@router.message(Command("leaderboard", "reyting", "top", "rating"))
@router.message(ActionFilter("leaderboard"))
@router.message(F.text.func(lambda t: bot_menu_service.match_action(t)[0] == "leaderboard" if t else False))
@router.message(F.text.in_(LEADERBOARD_BUTTON_TEXTS))
@router.message(F.text.func(lambda t: bool(t and any(k in t.lower() for k in ["reyting", "рейтинг", "leaderboard", "top o'yin", "top 10", "global reyting"]))))
async def handle_leaderboard(message: Message):
    """
    Display Global Leaderboard based on FX Coins balance:
    1. Unformed leaderboard handling with clear explanatory message.
    2. Top-10 rankings formatted safely in HTML with rank badges.
    3. User's personal rank if below Top 10 (omitted if user is inside Top 10).
    4. Exact coin gap calculation between user and 10th place.
    """
    lang = await get_user_language(message.from_user.id)
    if lang not in LEADERBOARD_I18N:
        lang = "uz"
    t = LEADERBOARD_I18N[lang]
    main_kb = await async_get_main_keyboard(lang, telegram_id=message.from_user.id)
    play_url = bot_menu_service.get_play_url()

    try:
        async with AsyncSessionLocal() as session:
            # 1. Fetch Top 10 real players by coins (strictly real humans)
            stmt_top = (
                select(User)
                .where(User.is_banned == False, User.is_bot == False)
                .order_by(User.coins.desc(), User.id.asc())
                .limit(10)
            )
            res_top = await session.execute(stmt_top)
            top_users = res_top.scalars().all()

            # 2. Total active real players count
            stmt_total = select(func.count(User.id)).where(User.is_banned == False, User.is_bot == False)
            total_players = (await session.execute(stmt_total)).scalar() or 0

            # 3. Current user details
            stmt_curr = select(User).where(User.telegram_id == message.from_user.id)
            curr_user = (await session.execute(stmt_curr)).scalar_one_or_none()

            # Check if leaderboard has activity (>0 coins)
            has_activity = any((int(u.coins or 0) > 0) for u in top_users)

            if not top_users or not has_activity:
                # REYTING HALI SHAKLLANMAGAN HOLAT
                empty_text = (
                    f"{t['empty_title']}\n\n"
                    f"{t['empty_desc']}\n\n"
                    f"{t['total_players'].format(total=total_players)}"
                )
                inline_kb = InlineKeyboardMarkup(inline_keyboard=[
                    [InlineKeyboardButton(text=t["play_btn"], web_app=WebAppInfo(url=play_url))]
                ])
                await message.answer(empty_text, reply_markup=inline_kb, parse_mode="HTML")
                return

            # REYTING SHAKLLANGAN HOLAT
            user_rank = None
            is_in_top10 = False

            if curr_user:
                curr_coins = int(curr_user.coins or 0)
                rank_stmt = (
                    select(func.count(User.id))
                    .where(
                        User.is_banned == False,
                        User.is_bot == False,
                        or_(
                            User.coins > curr_coins,
                            and_(User.coins == curr_coins, User.id < curr_user.id)
                        )
                    )
                )
                user_rank = ((await session.execute(rank_stmt)).scalar() or 0) + 1
                is_in_top10 = (user_rank <= 10)

            # 5. Top 10 ro'yxatini shakllantirish
            rank_badges = ["🥇", "🥈", "🥉", "4️⃣", "5️⃣", "6️⃣", "7️⃣", "8️⃣", "9️⃣", "🔟"]
            lines = []

            for idx, u in enumerate(top_users):
                badge = rank_badges[idx] if idx < len(rank_badges) else f"#{idx+1}"
                raw_name = u.in_game_name or u.username or f"Player {u.telegram_id}"
                safe_name = html.escape(str(raw_name))
                coins_val = f"{int(u.coins or 0):,}"

                is_me = (curr_user and u.id == curr_user.id)
                you_tag = f" <b>{t['you_label']}</b>" if is_me else ""
                pts_label = t.get("pts_unit", "FXC")

                lines.append(f"{badge} <b>{safe_name}</b> — <code>{coins_val}</code> {pts_label}{you_tag}")

            table_str = "\n".join(lines)

            # 6. Foydalanuvchi holati bloki
            user_status_block = ""
            if curr_user:
                if not is_in_top10:
                    tenth_user = top_users[min(9, len(top_users) - 1)]
                    tenth_coins = int(tenth_user.coins or 0)
                    curr_coins = int(curr_user.coins or 0)
                    diff = max(0, tenth_coins - curr_coins)

                    diff_msg = (
                        t["diff_needed"].format(diff=f"{diff:,}")
                        if diff > 0
                        else t["diff_tied"]
                    )

                    user_status_block = (
                        f"\n\n{t['your_status_header']}\n"
                        f"{t['your_rank'].format(rank=user_rank, total=total_players)}\n"
                        f"{t['your_elo'].format(elo=f'{curr_coins:,}')}\n"
                        f"{diff_msg}"
                    )
            else:
                user_status_block = f"\n\n{t['not_registered']}"

            from app.models.season import Season
            stmt_season = select(Season).where(Season.is_active == True).order_by(Season.id.desc()).limit(1)
            active_season = (await session.execute(stmt_season)).scalar_one_or_none()

            header_banner = t['title']
            if active_season and active_season.is_active and active_season.end_date:
                now_dt = datetime.utcnow()
                end_dt = active_season.end_date.replace(tzinfo=None) if active_season.end_date.tzinfo else active_season.end_date
                diff_sec = max(0, int((end_dt - now_dt).total_seconds()))
                days_left = diff_sec // 86400
                hours_left = (diff_sec % 86400) // 3600
                mins_left = (diff_sec % 3600) // 60
                header_banner = (
                    f"🏆 <b>{active_season.name.upper()} — TOP-10</b>\n"
                    f"⏳ <i>Tugashiga: {days_left} kun, {hours_left} soat, {mins_left} daqiqa qoldi</i>\n"
                    f"🎁 <i>Top-3 Sovrin: 🥇 {active_season.prize_1st or '1800 UC'} | 🥈 {active_season.prize_2nd or '660 UC'} | 🥉 {active_season.prize_3rd or '325 UC'}</i>"
                )
            else:
                header_banner = (
                    f"{t['title']}\n"
                    f"⏸️ <i>Hozirda musobaqalar tanaffusda. Tez orada yangi musobaqa boshlanadi!</i>"
                )

            full_text = (
                f"{header_banner}\n\n"
                f"{table_str}"
                f"{user_status_block}\n\n"
                f"{t['total_players'].format(total=total_players)}"
            )

            inline_kb = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text=t["open_miniapp_btn"], web_app=WebAppInfo(url=play_url))]
            ])

            await message.answer(full_text, reply_markup=inline_kb, parse_mode="HTML")

    except Exception as e:
        logger.exception(f"Error handling leaderboard: {e}")
        fallback_text = (
            "🏆 <b>GLOBAL REYTING — FX ARENA</b>\n\n"
            "Reyting jadvalini to'liq ko'rish uchun quyidagi tugmani bosing:"
        )
        inline_kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🏆 Reytingni Ko'rish (Mini App)", web_app=WebAppInfo(url=play_url))]
        ])
        await message.answer(fallback_text, reply_markup=inline_kb, parse_mode="HTML")


@router.message(ActionFilter("rules"))
@router.message(F.text.func(lambda t: bot_menu_service.match_action(t)[0] == "rules"))
@router.message(F.text.in_(RULES_BUTTON_TEXTS))
async def handle_rules_guide(message: Message):
    """Display FX ARENA rules and guide."""
    lang = await get_user_language(message.from_user.id)
    text = get_text("rules_guide", lang)
    main_kb = await async_get_main_keyboard(lang, telegram_id=message.from_user.id)
    
    btn_text = "📨 Shikoyat & Takliflar (/feedback)" if lang == "uz" else ("📨 Жалобы & Предложения (/feedback)" if lang == "ru" else "📨 Feedback & Support (/feedback)")
    inline_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=btn_text, callback_data="open_feedback_hub")]
    ])
    await message.answer(text, reply_markup=inline_kb, parse_mode="Markdown")


@router.message(ActionFilter("play"))
@router.message(F.text.func(lambda t: bot_menu_service.match_action(t)[0] == "play"))
@router.message(F.text.in_(PLAY_BUTTON_TEXTS))
async def handle_play_text(message: Message):
    """If user clicks a Play button that was sent as text instead of WebApp, provide direct 1-tap Mini App button."""
    lang = await get_user_language(message.from_user.id)
    from app.bot.utils import is_user_phone_registered
    if not await is_user_phone_registered(message.from_user.id):
        from app.bot.keyboards import get_contact_request_keyboard
        prompt_text = get_text("request_contact_prompt", lang)
        await message.answer(prompt_text, reply_markup=get_contact_request_keyboard(lang), parse_mode="Markdown")
        return

    play_url = bot_menu_service.get_play_url()
    main_kb = await async_get_main_keyboard(lang, telegram_id=message.from_user.id)
    
    inline_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🎮 FX ARENA (Mini App)", web_app=WebAppInfo(url=play_url))]
    ])
    
    text = (
        "🎮 **FX ARENA — PUBG Mobile TMA Ekosistemasi**\n\n"
        "⚡ 3D Tanga bosish, Omad barabanini aylantirish va 25-talik sirli kartalarni ochish uchun pastdagi tugmani bosing:"
    )
    await message.answer(text, reply_markup=inline_kb, parse_mode="Markdown")


@router.message(ActionFilter("url"))
@router.message(F.text.func(lambda t: bot_menu_service.match_action(t)[0] == "url"))
async def handle_external_url(message: Message):
    """Handle external URL buttons by providing direct inline link."""
    _, btn = bot_menu_service.match_action(message.text)
    if not btn:
        return
        
    url = clean_url(btn.get("payload"))
    btn_text = btn.get("text_uz") or "Havolaga o'tish"
    lang = await get_user_language(message.from_user.id)
    main_kb = await async_get_main_keyboard(lang, telegram_id=message.from_user.id)
    
    inline_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=f"🔗 {btn_text}", url=url)]
    ])
    await message.answer(f"🌐 **{btn_text}** havolasi:", reply_markup=inline_kb, parse_mode="Markdown")


REFERRAL_BUTTON_TEXTS = [
    "👥 Do'stlarni Taklif Qilish",
    "👥 Пригласить Друзей",
    "👥 Invite Friends",
    "Do'stlarni Taklif Qilish",
    "Пригласить Друзей",
    "Invite Friends",
]


@router.message(Command("referral", "referrals", "invite", "ref"))
@router.message(ActionFilter("referrals"))
@router.message(F.text.func(lambda t: bot_menu_service.match_action(t)[0] == "referrals" if t else False))
@router.message(F.text.in_(REFERRAL_BUTTON_TEXTS))
async def handle_referrals(message: Message):
    """Display user's personal referral link, squad rank, earnings stats, and share/claim actions."""
    if referral_service.get_bot_username() == "fx_arena_bot":
        try:
            me = await message.bot.get_me()
            if me and me.username:
                referral_service.set_bot_username(me.username)
        except Exception:
            pass

    user = await get_or_create_user(
        telegram_id=message.from_user.id,
        username=message.from_user.username,
        first_name=message.from_user.first_name,
    )
    lang = (user.language or "uz").lower()
    if lang not in ("uz", "ru", "en"):
        lang = "uz"

    async with AsyncSessionLocal() as session:
        overview = await referral_service.get_user_referral_overview(session, user)

    main_kb = await async_get_main_keyboard(lang, telegram_id=message.from_user.id)
    play_url = bot_menu_service.get_play_url()

    rank = overview["current_rank"]
    bot_link = overview["bot_referral_link"]
    per_coins = int(rank["per_invite_coins"])
    per_spins = int(rank["per_invite_spins"])
    welcome_coins = int(overview["welcome_bonus_coins"])
    welcome_spins = int(overview["welcome_bonus_spins"])
    ref_count = int(overview["referrals_count"])
    pending_count = int(overview["pending_referrals_count"])
    earned_coins = int(overview["referral_coins_earned"])
    earned_spins = int(overview["referral_spins_earned"])
    claimable_count = int(overview["claimable_milestones_count"])

    share_text_key = f"share_text_{lang}"
    raw_share_text = overview.get(share_text_key) or overview.get("share_text_uz") or ""
    share_url = (
        f"https://t.me/share/url?url={urllib.parse.quote(bot_link, safe='')}"
        f"&text={urllib.parse.quote(raw_share_text, safe='')}"
    )

    per_invite_str = f"+{per_coins:,} FX Coin" + (f" + {per_spins} Spin" if per_spins > 0 else "")
    welcome_str = f"+{welcome_coins:,} FX Coin" + (f" + {welcome_spins} Spin" if welcome_spins > 0 else "")
    safe_rank = html.escape(f"{rank['badge_emoji']} {rank.get(f'title_{lang}') or rank['title_uz']}")
    safe_link = html.escape(bot_link)

    if lang == "ru":
        status_note = "\n⚠️ <i>Реферальная система временно приостановлена администратором.</i>\n" if not overview["is_enabled"] else ""
        text = (
            f"👥 <b>ПРИГЛАСИТЬ ДРУЗЕЙ (РЕФЕРАЛЬНАЯ ПРОГРАММА)</b>{status_note}\n\n"
            f"🎖 <b>Ваш Squad Ранг:</b> {safe_rank} (<code>{rank['rate_multiplier']}x</code>)\n"
            f"🎁 <b>За каждого друга:</b> <b>{per_invite_str}</b>\n"
            f"🆕 <b>Бонус новому другу:</b> <b>{welcome_str}</b>\n\n"
            f"📊 <b>Ваша статистика:</b>\n"
            f"• Подтверждённые друзья: <b>{ref_count}</b>\n"
            f"• Ожидают подписки: <b>{pending_count}</b>\n"
            f"• Заработано всего: <b>{earned_coins:,} FXC</b> | <b>{earned_spins} Spin</b>\n"
            f"• Доступно сундуков этапов: <b>{claimable_count}</b>\n\n"
            f"🔗 <b>Ваша личная ссылка:</b>\n<code>{safe_link}</code>"
        )
        share_btn_text = "📤 Поделиться с друзьями"
        claim_btn_text = "🎁 Забрать награды этапов (Mini App)"
    elif lang == "en":
        status_note = "\n⚠️ <i>The referral system is temporarily paused by the administrator.</i>\n" if not overview["is_enabled"] else ""
        text = (
            f"👥 <b>INVITE FRIENDS (REFERRAL PROGRAM)</b>{status_note}\n\n"
            f"🎖 <b>Your Squad Rank:</b> {safe_rank} (<code>{rank['rate_multiplier']}x</code>)\n"
            f"🎁 <b>Per invited friend:</b> <b>{per_invite_str}</b>\n"
            f"🆕 <b>Friend welcome bonus:</b> <b>{welcome_str}</b>\n\n"
            f"📊 <b>Your Stats:</b>\n"
            f"• Confirmed friends: <b>{ref_count}</b>\n"
            f"• Pending verification: <b>{pending_count}</b>\n"
            f"• Total earned: <b>{earned_coins:,} FXC</b> | <b>{earned_spins} Spin</b>\n"
            f"• Claimable milestone chests: <b>{claimable_count}</b>\n\n"
            f"🔗 <b>Your personal invite link:</b>\n<code>{safe_link}</code>"
        )
        share_btn_text = "📤 Share with Friends"
        claim_btn_text = "🎁 Claim Milestone Rewards (Mini App)"
    else:
        status_note = "\n⚠️ <i>Referal tizimi administrator tomonidan vaqtincha to'xtatilgan.</i>\n" if not overview["is_enabled"] else ""
        text = (
            f"👥 <b>DO'STLARNI TAKLIF QILISH (REFERAL TIZIMI)</b>{status_note}\n\n"
            f"🎖 <b>Squad Unvoningiz:</b> {safe_rank} (<code>{rank['rate_multiplier']}x</code>)\n"
            f"🎁 <b>Har bir do'st uchun:</b> <b>{per_invite_str}</b>\n"
            f"🆕 <b>Do'stingizga boshlang'ich bonus:</b> <b>{welcome_str}</b>\n\n"
            f"📊 <b>Sizning statistikangiz:</b>\n"
            f"• Tasdiqlangan do'stlar: <b>{ref_count} ta</b>\n"
            f"• Kanal obunasi kutilmoqda: <b>{pending_count} ta</b>\n"
            f"• Jami ishlab topilgan: <b>{earned_coins:,} FXC</b> | <b>{earned_spins} Spin</b>\n"
            f"• Olishga tayyor bosqich sandiqlari: <b>{claimable_count} ta</b>\n\n"
            f"🔗 <b>Shaxsiy taklif havolangiz:</b>\n<code>{safe_link}</code>"
        )
        share_btn_text = "📤 Do'stlarga Ulashish"
        claim_btn_text = "🎁 Bosqichli Bonuslarni Olish (Mini App)"

    inline_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text=share_btn_text, url=share_url)],
        [InlineKeyboardButton(text=claim_btn_text, web_app=WebAppInfo(url=play_url))]
    ])

    await message.answer(text, reply_markup=inline_kb, parse_mode="HTML")


# Admin Panel Access Handler
ADMIN_PANEL_TEXTS = [
    "🛡️ Admin Panel", "🛡️ Админ Панель", "Admin Panel", "Админ Панель", "/admin", "admin"
]


@router.message(Command("admin"))
@router.message(ActionFilter("admin_panel"))
@router.message(F.text.func(lambda t: bot_menu_service.match_action(t)[0] == "admin_panel"))
@router.message(F.text.in_(ADMIN_PANEL_TEXTS))
async def handle_admin_panel(message: Message):
    """Handle Admin Panel button or command with strict RBAC verification."""
    user_id = message.from_user.id
    is_admin = await bot_menu_service.is_admin(user_id)
    lang = await get_user_language(user_id)
    main_kb = get_main_keyboard(lang, telegram_id=user_id, is_admin=is_admin)
    prompt_text = get_text("main_menu_prompt", lang)
    
    if not is_admin:
        await message.answer(
            "⛔ <b>Kirish taqiqlangan!</b>\n\n"
            "Ushbu bo'lim va boshqaruv funksiyalari faqat tizimda ro'yxatdan o'tgan administratorlar uchun mo'ljallangan.",
            reply_markup=main_kb,
            parse_mode="HTML"
        )
        return

    admin_url = bot_menu_service.get_admin_url()
    inline_kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🛡️ Admin Panel (Mini App)", web_app=WebAppInfo(url=admin_url))],
        [InlineKeyboardButton(text="🌐 Brauzerda Ochish", url=admin_url)]
    ])
    
    await message.answer(
        "🛡️ <b>FX ARENA Boshqaruv Paneli (Admin Panel)</b>\n\n"
        "Siz tizim administratori sifatida muvaffaqiyatli tasdiqlandingiz.\n\n"
        "Boshqaruv paneliga quyidagi tugmalar orqali kirishingiz mumkin:\n"
        "• <b>Mini App:</b> Telegram ichida to'liq boshqaruv\n"
        "• <b>Brauzerda:</b> Kompyuter yoki tashqi brauzerda ochish",
        reply_markup=inline_kb,
        parse_mode="HTML"
    )

