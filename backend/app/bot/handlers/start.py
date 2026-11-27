import asyncio
from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import (
    Message,
    CallbackQuery,
    MenuButtonWebApp,
    WebAppInfo,
    InlineKeyboardMarkup,
    InlineKeyboardButton
)

from sqlalchemy import select
from app.db.session import AsyncSessionLocal
from app.models.user import User
from app.bot.utils import get_or_create_user, get_user_language, is_user_phone_registered
from app.bot.locales import get_text
from app.bot.keyboards import (
    get_main_keyboard,
    async_get_main_keyboard,
    get_contact_request_keyboard,
    is_back_button
)
from app.services.bot_menu_service import bot_menu_service
from app.services.mandatory_subscription_service import mandatory_sub_service
from app.services.referral_service import referral_service

router = Router()


@router.message(CommandStart())
async def cmd_start(message: Message):
    """Handle /start command, referral deep-link, and persistent Mini App chat menu button."""
    if referral_service.get_bot_username() == "fx_arena_bot":
        try:
            me = await message.bot.get_me()
            if me and me.username:
                referral_service.set_bot_username(me.username)
        except Exception:
            pass

    ref_id = referral_service.parse_referral_param(message.text)
    user = await get_or_create_user(
        telegram_id=message.from_user.id,
        username=message.from_user.username,
        first_name=message.from_user.first_name,
        referrer_tg_id=ref_id,
        qualify_now=True,
        bot=message.bot,
    )
    lang = user.language or "uz"

    # Step 1: Enforce phone number verification via Share Contact (Super Admins bypass)
    is_super = mandatory_sub_service.is_super_admin_sync(message.from_user.id) or await mandatory_sub_service.is_super_admin(message.from_user.id)
    if not is_super and not user.phone_number:
        prompt_text = get_text("request_contact_prompt", lang)
        contact_kb = get_contact_request_keyboard(lang)
        await message.answer(prompt_text, reply_markup=contact_kb, parse_mode="Markdown")
        return
    
    welcome_text = get_text("welcome", lang)
    keyboard = await async_get_main_keyboard(lang, telegram_id=message.from_user.id)
    
    # Configure native Telegram bottom-left WebApp Menu Button for seamless iOS & Android launches (non-blocking)
    try:
        play_url = bot_menu_service.get_play_url()
        asyncio.create_task(
            message.bot.set_chat_menu_button(
                chat_id=message.chat.id,
                menu_button=MenuButtonWebApp(text="🎮 FX ARENA", web_app=WebAppInfo(url=play_url))
            )
        )
    except Exception:
        pass

    await message.answer(welcome_text, reply_markup=keyboard, parse_mode="Markdown")

    # If the user is an authorized admin / super admin, send the direct Admin Panel access card
    is_admin = await bot_menu_service.is_admin(message.from_user.id)
    if is_admin:
        admin_url = bot_menu_service.get_admin_url()
        admin_inline = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🛡️ Boshqaruv Paneli (Mini App)", web_app=WebAppInfo(url=admin_url))],
            [InlineKeyboardButton(text="🌐 Brauzerda Ochish", url=admin_url)]
        ])
        admin_greeting = (
            "👑 <b>Hurmatli Tizim Bosh Administratori!</b>\n\n"
            "Siz tizimga muvaffaqiyatli tanildingiz. Boshqaruv paneli (Admin HUD) pastki menyuga qo'shildi hamda quyidagi tugma orqali to'g'ridan-to'g'ri kirishingiz mumkin:\n\n"
            "• <b>Mini App:</b> Telegram ichida to'liq admin boshqaruv\n"
            "• <b>Brauzerda:</b> Tashqi brauzerda ochish"
        )
        await message.answer(admin_greeting, reply_markup=admin_inline, parse_mode="HTML")


@router.message(F.contact)
async def handle_contact_submission(message: Message):
    """
    Handle Telegram Share Contact event.
    Enforces anti-spoofing check, normalizes international phone number,
    and unlocks Mini App access.
    """
    contact = message.contact
    telegram_id = message.from_user.id
    lang = await get_user_language(telegram_id)

    # 1. Anti-Spoofing Security Verification (must be sender's own contact)
    if contact.user_id != telegram_id:
        await message.answer(
            get_text("fake_contact_error", lang),
            reply_markup=get_contact_request_keyboard(lang),
            parse_mode="Markdown"
        )
        return

    # 2. Normalize Phone Number to E.164-like standard
    raw_phone = (contact.phone_number or "").strip()
    digits_only = "".join(c for c in raw_phone if c.isdigit() or c == "+")
    normalized_phone = digits_only if digits_only.startswith("+") else f"+{digits_only}"

    # 3. Persist to Database
    async with AsyncSessionLocal() as session:
        stmt = select(User).where(User.telegram_id == telegram_id)
        res = await session.execute(stmt)
        user = res.scalar_one_or_none()
        if user:
            user.phone_number = normalized_phone
            await session.commit()

    # 4. Configure native Telegram bottom-left WebApp Menu Button (non-blocking)
    try:
        play_url = bot_menu_service.get_play_url()
        asyncio.create_task(
            message.bot.set_chat_menu_button(
                chat_id=message.chat.id,
                menu_button=MenuButtonWebApp(text="🎮 FX ARENA", web_app=WebAppInfo(url=play_url))
            )
        )
    except Exception:
        pass

    # 5. Send registration success confirmation and main menu
    success_msg = get_text("contact_registered_success", lang).format(phone=normalized_phone)
    keyboard = await async_get_main_keyboard(lang, telegram_id=telegram_id)
    await message.answer(success_msg, reply_markup=keyboard, parse_mode="Markdown")

    # 6. Admin Greeting Card if authorized admin
    is_admin = await bot_menu_service.is_admin(telegram_id)
    if is_admin:
        admin_url = bot_menu_service.get_admin_url()
        admin_inline = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="🛡️ Boshqaruv Paneli (Mini App)", web_app=WebAppInfo(url=admin_url))],
            [InlineKeyboardButton(text="🌐 Brauzerda Ochish", url=admin_url)]
        ])
        admin_greeting = (
            "👑 <b>Hurmatli Tizim Bosh Administratori!</b>\n\n"
            "Siz tizimga muvaffaqiyatli tanildingiz. Boshqaruv paneli (Admin HUD) pastki menyuga qo'shildi hamda quyidagi tugma orqali to'g'ridan-to'g'ri kirishingiz mumkin:\n\n"
            "• <b>Mini App:</b> Telegram ichida to'liq admin boshqaruv\n"
            "• <b>Brauzerda:</b> Tashqi brauzerda ochish"
        )
        await message.answer(admin_greeting, reply_markup=admin_inline, parse_mode="HTML")


@router.message(F.text.regexp(r"^\+?\d{7,15}$"))
async def handle_manual_phone_attempt(message: Message):
    """Politely guide users who type raw phone digits to press the secure Share Contact button."""
    if not await is_user_phone_registered(message.from_user.id):
        lang = await get_user_language(message.from_user.id)
        await message.answer(
            get_text("manual_phone_notice", lang),
            reply_markup=get_contact_request_keyboard(lang),
            parse_mode="Markdown"
        )


@router.message(Command("menu"))
async def cmd_menu(message: Message):
    """Handle /menu command to display main menu."""
    lang = await get_user_language(message.from_user.id)
    if not await is_user_phone_registered(message.from_user.id):
        prompt_text = get_text("request_contact_prompt", lang)
        contact_kb = get_contact_request_keyboard(lang)
        await message.answer(prompt_text, reply_markup=contact_kb, parse_mode="Markdown")
        return

    text = get_text("main_menu_prompt", lang)
    keyboard = await async_get_main_keyboard(lang, telegram_id=message.from_user.id)
    
    try:
        play_url = bot_menu_service.get_play_url()
        await message.bot.set_chat_menu_button(
            chat_id=message.chat.id,
            menu_button=MenuButtonWebApp(text="🎮 FX ARENA", web_app=WebAppInfo(url=play_url))
        )
    except Exception:
        pass

    await message.answer(text, reply_markup=keyboard)


@router.message(is_back_button)
@router.message(F.text.func(is_back_button))
async def handle_back_button(message: Message):
    """Handle '⬅️ Ortga' / Back button from any sub-menu."""
    lang = await get_user_language(message.from_user.id)
    text = get_text("back_to_main", lang)
    keyboard = await async_get_main_keyboard(lang, telegram_id=message.from_user.id)
    
    await message.answer(text, reply_markup=keyboard, parse_mode="Markdown")


@router.callback_query(F.data == "check_subscription")
async def handle_check_subscription(callback: CallbackQuery):
    """Verify channel membership on demand when user clicks '✅ Tasdiqlash'."""
    telegram_id = callback.from_user.id
    lang = await get_user_language(telegram_id)

    # Force fresh verification without cache
    is_sub, channels, status_code, seconds_left = await mandatory_sub_service.check_user_subscription(
        callback.bot, telegram_id, force_fresh=True
    )

    if is_sub:
        success_alerts = {
            "uz": "🎉 Tabriklaymiz! Barcha havolalarga a'zoligingiz tasdiqlandi. Xush kelibsiz!",
            "ru": "🎉 Поздравляем! Ваша подписка на все каналы успешно подтверждена. Добро пожаловать!",
            "en": "🎉 Congratulations! Your subscription has been verified. Welcome to FX ARENA!"
        }
        await callback.answer(success_alerts.get(lang, "🎉 A'zoligingiz tasdiqlandi!"), show_alert=False)

        # Remove the subscription prompt
        try:
            await callback.message.delete()
        except Exception:
            pass

        # Send main welcome and reply keyboard (and qualify pending referral if any)
        user = await get_or_create_user(
            telegram_id=telegram_id,
            username=callback.from_user.username,
            first_name=callback.from_user.first_name,
            qualify_now=True,
            bot=callback.bot,
        )
        user_lang = user.language or lang

        # If user hasn't registered their phone number yet, enforce Share Contact registration (Super Admins bypass)
        is_super = mandatory_sub_service.is_super_admin_sync(telegram_id) or await mandatory_sub_service.is_super_admin(telegram_id)
        if not is_super and not user.phone_number:
            prompt_text = get_text("request_contact_prompt", user_lang)
            contact_kb = get_contact_request_keyboard(user_lang)
            await callback.message.answer(prompt_text, reply_markup=contact_kb, parse_mode="Markdown")
            return

        welcome_text = get_text("welcome", user_lang)
        keyboard = await async_get_main_keyboard(user_lang, telegram_id=telegram_id)

        try:
            play_url = bot_menu_service.get_play_url()
            await callback.bot.set_chat_menu_button(
                chat_id=callback.message.chat.id,
                menu_button=MenuButtonWebApp(text="🎮 FX ARENA", web_app=WebAppInfo(url=play_url))
            )
        except Exception:
            pass

        await callback.message.answer(welcome_text, reply_markup=keyboard, parse_mode="Markdown")

        # If the user is an authorized admin / super admin, send the direct Admin Panel access card
        is_admin = await bot_menu_service.is_admin(telegram_id)
        if is_admin:
            admin_url = bot_menu_service.get_admin_url()
            admin_inline = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="🛡️ Boshqaruv Paneli (Mini App)", web_app=WebAppInfo(url=admin_url))],
                [InlineKeyboardButton(text="🌐 Brauzerda Ochish", url=admin_url)]
            ])
            admin_greeting = (
                "👑 <b>Hurmatli Tizim Bosh Administratori!</b>\n\n"
                "Siz tizimga muvaffaqiyatli tanildingiz. Boshqaruv paneli (Admin HUD) pastki menyuga qo'shildi hamda quyidagi tugma orqali to'g'ridan-to'g'ri kirishingiz mumkin:\n\n"
                "• <b>Mini App:</b> Telegram ichida to'liq admin boshqaruv\n"
                "• <b>Brauzerda:</b> Tashqi brauzerda ochish"
            )
            await callback.message.answer(admin_greeting, reply_markup=admin_inline, parse_mode="HTML")
    elif status_code == "waiting_timer":
        # Smart timer countdown alert for external links
        timer_alert = mandatory_sub_service.get_waiting_alert(lang, seconds_left)
        await callback.answer(timer_alert, show_alert=True)
    else:
        fail_alert = mandatory_sub_service.get_not_joined_alert(lang)
        await callback.answer(fail_alert, show_alert=True)

        # Update the inline keyboard to reflect channel statuses
        new_markup = mandatory_sub_service.build_subscription_markup(lang, channels)
        try:
            await callback.message.edit_reply_markup(reply_markup=new_markup)
        except Exception:
            pass

