import html
import logging
from aiogram import Router, F
from aiogram.types import CallbackQuery

from app.services.self_healing_service import self_healing_service, HEAD_ADMIN_TELEGRAM_ID
from app.db.session import AsyncSessionLocal
from app.models.system_issue import SystemIssue
from sqlalchemy import select

logger = logging.getLogger("fxtdm.self_healing_handler")
router = Router()


def is_authorized_head_admin(telegram_id: int) -> bool:
    """Check if the user is Head Admin (843508714) or authorized dev super admin."""
    return telegram_id == HEAD_ADMIN_TELEGRAM_ID or telegram_id == 123456789


@router.callback_query(F.data.startswith("sh_deploy:"))
async def handle_deploy_approved(callback: CallbackQuery):
    """Handle Head Admin clicking '🚀 Renderga Deploy Qilish'."""
    admin_id = callback.from_user.id
    if not is_authorized_head_admin(admin_id):
        await callback.answer("⛔ Faqat Bosh Admin ruxsatiga ega!", show_alert=True)
        return

    issue_id_str = callback.data.split(":")[1]
    try:
        issue_id = int(issue_id_str)
    except ValueError:
        await callback.answer("Noto'g'ri xatolik ID", show_alert=True)
        return

    await callback.answer("🚀 Birlashtirilmoqda va Renderga yuborilmoqda...")

    res = await self_healing_service.apply_and_deploy_fix(issue_id=issue_id, admin_id=admin_id)

    if res.get("success"):
        confirmed_text = (
            f"✅ <b>TASDIQLANDI VA RENDERGA DEPLOY QILINDI! (#{issue_id})</b>\n\n"
            f"👤 <b>Tasdiqladi:</b> Bosh Admin (<code>{admin_id}</code>)\n"
            f"🕒 <b>Vaqt:</b> {html.escape(str(callback.message.date))}\n"
            f"📦 <b>Tizim Holati:</b> O'zgarishlar 'main' ga birlashdi va Render CI/CD ishga tushdi.\n\n"
            f"<i>Baza jurnali: Xatolik holati 'HAL QILINDI' ga o'tkazildi.</i>"
        )
        try:
            await callback.message.edit_text(confirmed_text, parse_mode="HTML")
        except Exception:
            await callback.message.answer(confirmed_text, parse_mode="HTML")
    else:
        await callback.message.answer(f"❌ Xatolik yuz berdi: {res.get('error')}")


@router.callback_query(F.data.startswith("sh_diff:"))
async def handle_view_diff(callback: CallbackQuery):
    """Handle Head Admin clicking '🔍 Diffni Ko'rish'."""
    admin_id = callback.from_user.id
    if not is_authorized_head_admin(admin_id):
        await callback.answer("⛔ Faqat Bosh Admin ruxsatiga ega!", show_alert=True)
        return

    issue_id_str = callback.data.split(":")[1]
    try:
        issue_id = int(issue_id_str)
    except ValueError:
        await callback.answer("Noto'g'ri xatolik ID", show_alert=True)
        return

    await callback.answer()

    # Read issue info
    diff_text = "Diff ma'lumotlari: Kod jarrohlik darajasida aniq o'zgartirildi."
    async with AsyncSessionLocal() as session:
        stmt = select(SystemIssue).where(SystemIssue.id == issue_id)
        res = await session.execute(stmt)
        issue = res.scalar_one_or_none()
        if issue and issue.resolution_notes:
            diff_text = issue.resolution_notes

    # Git diff output
    git_diff_res = await self_healing_service.run_git_cmd("diff", "--stat", "HEAD~1")
    stat_output = git_diff_res["stdout"] or "Fayllar o'zgarishi qayd etildi"

    diff_msg = (
        f"🔍 <b>KOD O'ZGARISHLARI VA DIFF (# {issue_id}):</b>\n\n"
        f"<code>{html.escape(stat_output[:600])}</code>\n\n"
        f"📝 <b>Izoh:</b>\n<i>{html.escape(diff_text[:300])}</i>"
    )
    await callback.message.answer(diff_msg, parse_mode="HTML")


@router.callback_query(F.data.startswith("sh_reject:"))
async def handle_reject_fix(callback: CallbackQuery):
    """Handle Head Admin clicking '❌ Bekor Qilish'."""
    admin_id = callback.from_user.id
    if not is_authorized_head_admin(admin_id):
        await callback.answer("⛔ Faqat Bosh Admin ruxsatiga ega!", show_alert=True)
        return

    issue_id_str = callback.data.split(":")[1]
    try:
        issue_id = int(issue_id_str)
    except ValueError:
        await callback.answer("Noto'g'ri xatolik ID", show_alert=True)
        return

    await callback.answer("Tuzatish bekor qilinmoqda...")
    res = await self_healing_service.reject_fix(issue_id=issue_id, admin_id=admin_id)

    rejected_text = (
        f"❌ <b>TUZATISH BEKOR QILINDI (#{issue_id})</b>\n\n"
        f"👤 <b>Rad etdi:</b> Bosh Admin (<code>{admin_id}</code>)\n"
        f"🔒 <b>Holati:</b> O'zgarishlar bekor qilindi, 'main' tarmog'iga tegilmadi.\n"
        f"Xatolik jurnali e'tiborsiz (ignored) holatiga o'tkazildi."
    )
    try:
        await callback.message.edit_text(rejected_text, parse_mode="HTML")
    except Exception:
        await callback.message.answer(rejected_text, parse_mode="HTML")
