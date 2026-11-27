import io
from datetime import datetime
from typing import AsyncGenerator
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.cell import WriteOnlyCell
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.user import User
from app.models.season import Season
from app.models.season_snapshot import SeasonLeaderboardSnapshot


class ExcelExportService:
    """
    High-performance, low-memory streaming Excel exporter for user intel.
    Built for Render.com's 512MB RAM constraint using openpyxl write_only mode.
    """

    @staticmethod
    async def generate_users_excel(db: AsyncSession) -> io.BytesIO:
        wb = Workbook(write_only=True)
        ws = wb.create_sheet(title="FX TDM Foydalanuvchilar")

        # Tactical Dark Cyber styling
        header_font = Font(name="Segoe UI", size=11, bold=True, color="00F5D4")
        header_fill = PatternFill(start_color="0B0F19", end_color="0B0F19", fill_type="solid")
        header_align = Alignment(horizontal="center", vertical="center", wrap_text=True)

        headers = [
            "№",
            "Telegram ID",
            "Telegram Username",
            "To'liq Ism",
            "Telefon Raqami",
            "PUBG Mobile ID",
            "In-Game Name",
            "Server",
            "Qurilma",
            "Jangovar Rol",
            "FX Tangalar",
            "Bonus Spinlar",
            "Energiya",
            "Kunlik Taplar",
            "Taklif Qilgan Do'stlari",
            "Referal Tangalari",
            "Referal Spinlari",
            "Holati (Ban)",
            "Ro'yxatdan o'tgan sana"
        ]

        # Write header row
        header_cells = []
        for col_name in headers:
            cell = WriteOnlyCell(ws, value=col_name)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_align
            header_cells.append(cell)
        ws.append(header_cells)

        # Body row styles
        row_font = Font(name="Segoe UI", size=10, color="E2E8F0")
        row_fill_even = PatternFill(start_color="131A2B", end_color="131A2B", fill_type="solid")
        row_fill_odd = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
        center_align = Alignment(horizontal="center", vertical="center")
        left_align = Alignment(horizontal="left", vertical="center")

        # Stream users in chunks of 500
        stmt = select(User).order_by(User.id.asc())
        result = await db.stream_scalars(stmt)

        counter = 1
        async for user in result:
            fill = row_fill_even if counter % 2 == 0 else row_fill_odd
            
            username_display = f"@{user.username}" if user.username else "Mavjud emas"
            phone_display = user.phone_number or "Kiritilmagan"
            status_display = "BLOKLANGAN" if user.is_banned else "FAOL"
            created_at_str = user.created_at.strftime("%Y-%m-%d %H:%M") if user.created_at else "-"

            row_values = [
                (counter, center_align),
                (str(user.telegram_id), center_align),
                (username_display, left_align),
                (user.first_name or "-", left_align),
                (phone_display, center_align),
                (user.pubg_id or "-", center_align),
                (user.in_game_name or "-", left_align),
                (user.server or "Yevropa", center_align),
                (user.device or "Telefon", center_align),
                (user.play_style or "Assaulter", center_align),
                (int(user.coins or 0), center_align),
                (int(user.bonus_spins or 0), center_align),
                (int(user.energy or 0), center_align),
                (int(user.daily_taps_count or 0), center_align),
                (int(user.referrals_count or 0), center_align),
                (int(user.referral_coins_earned or 0), center_align),
                (int(user.referral_spins_earned or 0), center_align),
                (status_display, center_align),
                (created_at_str, center_align)
            ]

            row_cells = []
            for val, align in row_values:
                c = WriteOnlyCell(ws, value=val)
                c.font = row_font
                c.fill = fill
                c.alignment = align
                row_cells.append(c)
            ws.append(row_cells)
            counter += 1

        output = io.BytesIO()
        wb.save(output)
        output.seek(0)
        return output

    @staticmethod
    def generate_tournament_archive_excel(
        tournament: Season,
        snapshots: list[SeasonLeaderboardSnapshot]
    ) -> io.BytesIO:
        """
        Generate high-fidelity Cyber Esports Excel archive for a finalized tournament.
        Contains: Rank, Nick/Name, PUBG ID, Telegram ID, Phone, Coins Collected,
        Tournament Referrals, Total Referrals, and Prize Won.
        """
        wb = Workbook(write_only=True)
        sheet_title = f"Musobaqa #{tournament.number} Natijalari"[:31]
        ws = wb.create_sheet(title=sheet_title)

        # Tactical Dark Cyber Gold & Neon Cyan styling
        header_font = Font(name="Segoe UI", size=11, bold=True, color="FFD700")
        header_fill = PatternFill(start_color="0B0F19", end_color="0B0F19", fill_type="solid")
        header_align = Alignment(horizontal="center", vertical="center", wrap_text=True)

        headers = [
            "O'rin",
            "Foydalanuvchi Niki / Ismi",
            "PUBG Mobile ID",
            "Telegram ID",
            "Telefon Raqami",
            "Musobaqada Yig'ilgan FX Coins",
            "Taklif Qilingan Do'stlar (Musobaqa)",
            "Jami Taklif Qilingan Do'stlar",
            "Yutilgan Mukofot / Sovrin",
            "Arxivlangan Sana"
        ]

        header_cells = []
        for col_name in headers:
            cell = WriteOnlyCell(ws, value=col_name)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_align
            header_cells.append(cell)
        ws.append(header_cells)

        # Body row styles
        row_font_default = Font(name="Segoe UI", size=10, color="E2E8F0")
        row_font_top1 = Font(name="Segoe UI", size=10, bold=True, color="F59E0B")
        row_font_top2 = Font(name="Segoe UI", size=10, bold=True, color="94A3B8")
        row_font_top3 = Font(name="Segoe UI", size=10, bold=True, color="D97706")

        fill_even = PatternFill(start_color="131A2B", end_color="131A2B", fill_type="solid")
        fill_odd = PatternFill(start_color="1E293B", end_color="1E293B", fill_type="solid")
        fill_top1 = PatternFill(start_color="241C0A", end_color="241C0A", fill_type="solid")
        fill_top2 = PatternFill(start_color="182232", end_color="182232", fill_type="solid")
        fill_top3 = PatternFill(start_color="24160A", end_color="24160A", fill_type="solid")

        center_align = Alignment(horizontal="center", vertical="center")
        left_align = Alignment(horizontal="left", vertical="center")

        for snap in snapshots:
            rank = snap.final_rank
            if rank == 1:
                row_font = row_font_top1
                row_fill = fill_top1
            elif rank == 2:
                row_font = row_font_top2
                row_fill = fill_top2
            elif rank == 3:
                row_font = row_font_top3
                row_fill = fill_top3
            else:
                row_font = row_font_default
                row_fill = fill_even if rank % 2 == 0 else fill_odd

            name_display = snap.username or snap.first_name or snap.in_game_name or f"User #{snap.user_id}"
            if snap.username and not name_display.startswith("@"):
                name_display = f"@{snap.username}"

            pubg_display = snap.pubg_id or "-"
            phone_display = snap.phone_number or "-"
            prize_display = snap.prize_won or "-"
            created_at_str = snap.created_at.strftime("%Y-%m-%d %H:%M") if snap.created_at else "-"

            row_values = [
                (f"#{rank}", center_align),
                (name_display, left_align),
                (pubg_display, center_align),
                (str(snap.telegram_id), center_align),
                (phone_display, center_align),
                (int(snap.coins_collected or 0), center_align),
                (int(snap.tournament_referrals or 0), center_align),
                (int(snap.total_referrals or 0), center_align),
                (prize_display, center_align),
                (created_at_str, center_align)
            ]

            row_cells = []
            for val, align in row_values:
                c = WriteOnlyCell(ws, value=val)
                c.font = row_font
                c.fill = row_fill
                c.alignment = align
                row_cells.append(c)
            ws.append(row_cells)

        output = io.BytesIO()
        wb.save(output)
        output.seek(0)
        return output

    @staticmethod
    async def generate_users_csv(db: AsyncSession) -> io.StringIO:
        """Lightweight CSV streaming generator fallback."""
        import csv
        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow([
            "ID", "Telegram_ID", "Username", "First_Name", "Phone_Number", "PUBG_ID",
            "In_Game_Name", "Server", "Device", "Play_Style",
            "Coins", "Bonus_Spins", "Energy", "Daily_Taps",
            "Referrals_Count", "Referral_Coins_Earned", "Referral_Spins_Earned",
            "Is_Banned", "Created_At"
        ])

        stmt = select(User).order_by(User.id.asc())
        result = await db.stream_scalars(stmt)

        async for u in result:
            writer.writerow([
                u.id,
                u.telegram_id,
                f"@{u.username}" if u.username else "",
                u.first_name or "",
                u.phone_number or "",
                u.pubg_id or "",
                u.in_game_name or "",
                u.server or "",
                u.device or "",
                u.play_style or "",
                int(u.coins or 0),
                int(u.bonus_spins or 0),
                int(u.energy or 0),
                int(u.daily_taps_count or 0),
                int(u.referrals_count or 0),
                int(u.referral_coins_earned or 0),
                int(u.referral_spins_earned or 0),
                "YES" if u.is_banned else "NO",
                u.created_at.isoformat() if u.created_at else ""
            ])

        output.seek(0)
        return output


excel_export_service = ExcelExportService()
