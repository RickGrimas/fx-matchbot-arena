import io
import json
import os
import re
import zipfile
from datetime import datetime, timedelta
from typing import Tuple, Optional
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.cell import WriteOnlyCell
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.task import Task
from app.models.user_task import UserTask
from app.models.user import User


class TaskReportService:
    @staticmethod
    def _safe_filename(name: Optional[str]) -> str:
        if not name:
            return "general"
        cleaned = re.sub(r'[^a-zA-Z0-9_\-\.]', '_', name)
        return cleaned[:30]

    @classmethod
    async def export_task_excel(cls, db: AsyncSession, task_id: int) -> Tuple[io.BytesIO, str]:
        """
        Generates structured, professional Excel report (.xlsx) for client/sponsor proof.
        Includes full player intelligence, completion timestamps, AI scores, and screenshot references.
        """
        t_stmt = select(Task).where(Task.id == task_id)
        t_res = await db.execute(t_stmt)
        task = t_res.scalar_one_or_none()
        if not task:
            raise ValueError(f"Task #{task_id} topilmadi")

        # Query completed user tasks joined with User
        stmt = (
            select(UserTask, User)
            .join(User, UserTask.user_id == User.id)
            .where(and_(UserTask.task_id == task_id, UserTask.status == "completed"))
            .order_by(UserTask.order_index.asc(), UserTask.completed_at.asc())
        )
        res = await db.execute(stmt)
        records = res.all()

        wb = Workbook(write_only=True)
        ws = wb.create_sheet(title=f"Task {task.id} Hisobot")

        # Tactical Header Styles
        header_font = Font(name="Segoe UI", size=11, bold=True, color="00F5D4")
        header_fill = PatternFill(start_color="0B0F19", end_color="0B0F19", fill_type="solid")
        header_align = Alignment(horizontal="center", vertical="center", wrap_text=True)

        headers = [
            "№ (Tartib)",
            "Telegram ID",
            "Telegram Username",
            "PUBG Mobile ID",
            "In-Game Name",
            "Vazifa Nomi",
            "Platforma",
            "Amal Turi",
            "Bajarilgan Vaqt (UTC)",
            "Bajarilgan Vaqt (Toshkent UZT)",
            "AI Ishonch Balli",
            "Skrinshot Fayl Nomi",
            "Skrinshot SHA256 Hash"
        ]

        # Write header
        header_cells = []
        for col_name in headers:
            cell = WriteOnlyCell(ws, value=col_name)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_align
            header_cells.append(cell)
        ws.append(header_cells)

        # Row Styles
        row_font = Font(name="Segoe UI", size=10, color="E2E8F0")
        row_fill_even = PatternFill(start_color="131A2B", end_color="131A2B", fill_type="solid")
        row_fill_odd = PatternFill(start_color="1A233A", end_color="1A233A", fill_type="solid")
        cell_align_left = Alignment(horizontal="left", vertical="center")
        cell_align_center = Alignment(horizontal="center", vertical="center")

        thin_side = Side(border_style="thin", color="1E293B")
        border = Border(left=thin_side, right=thin_side, top=thin_side, bottom=thin_side)

        for idx, (ut, u) in enumerate(records, start=1):
            fill = row_fill_even if idx % 2 == 0 else row_fill_odd
            
            # Format times
            completed_utc = ut.completed_at
            if completed_utc:
                completed_uzt = completed_utc + timedelta(hours=5)
                utc_str = completed_utc.strftime("%Y-%m-%d %H:%M:%S")
                uzt_str = completed_uzt.strftime("%Y-%m-%d %H:%M:%S")
            else:
                utc_str = "-"
                uzt_str = "-"

            # AI confidence score from log
            ai_score = "100%"
            if ut.ai_response_log:
                try:
                    log_data = json.loads(ut.ai_response_log)
                    score = log_data.get("confidence_score")
                    if score is not None:
                        ai_score = f"{round(float(score) * 100, 1)}%"
                except Exception:
                    pass

            screenshot_fname = os.path.basename(ut.local_screenshot_path) if ut.local_screenshot_path else "Mavjud emas"
            order_num = ut.order_index if ut.order_index is not None else idx

            row_data = [
                (order_num, cell_align_center),
                (u.telegram_id, cell_align_center),
                (f"@{u.username}" if u.username else "N/A", cell_align_left),
                (u.pubg_id or "N/A", cell_align_center),
                (u.in_game_name or u.first_name or "N/A", cell_align_left),
                (task.title, cell_align_left),
                (task.task_type.upper(), cell_align_center),
                (task.action_type.upper(), cell_align_center),
                (utc_str, cell_align_center),
                (uzt_str, cell_align_center),
                (ai_score, cell_align_center),
                (screenshot_fname, cell_align_left),
                (ut.screenshot_hash or "N/A", cell_align_center)
            ]

            row_cells = []
            for val, align in row_data:
                cell = WriteOnlyCell(ws, value=val)
                cell.font = row_font
                cell.fill = fill
                cell.alignment = align
                cell.border = border
                row_cells.append(cell)

            ws.append(row_cells)

        buffer = io.BytesIO()
        wb.save(buffer)
        buffer.seek(0)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M")
        sponsor_str = cls._safe_filename(task.sponsor_name or task.target_identifier)
        filename = f"fxtdm_task_{task.id}_{sponsor_str}_report_{timestamp}.xlsx"

        return buffer, filename

    @classmethod
    async def export_task_zip(cls, db: AsyncSession, task_id: int) -> Tuple[io.BytesIO, str]:
        """
        Generates full Proof Package ZIP archive containing:
        1. 00_Hisobot_Task_{id}_{sponsor}.xlsx (Excel summary)
        2. screenshots/proof_{order_index}_{telegram_id}.jpg (all client proof screenshots)
        """
        excel_buf, excel_filename = await cls.export_task_excel(db, task_id)

        t_stmt = select(Task).where(Task.id == task_id)
        t_res = await db.execute(t_stmt)
        task = t_res.scalar_one_or_none()

        stmt = (
            select(UserTask, User)
            .join(User, UserTask.user_id == User.id)
            .where(and_(UserTask.task_id == task_id, UserTask.status == "completed"))
            .order_by(UserTask.order_index.asc())
        )
        res = await db.execute(stmt)
        records = res.all()

        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            # 1. Add Excel report
            zf.writestr(f"00_{excel_filename}", excel_buf.getvalue())

            # 2. Add all existing screenshot proof files
            for idx, (ut, u) in enumerate(records, start=1):
                order_num = ut.order_index if ut.order_index is not None else idx
                if ut.local_screenshot_path and os.path.exists(ut.local_screenshot_path):
                    try:
                        with open(ut.local_screenshot_path, "rb") as f:
                            img_data = f.read()
                        arcname = f"screenshots/proof_{order_num:04d}_{u.telegram_id}.jpg"
                        zf.writestr(arcname, img_data)
                    except Exception as img_err:
                        pass

        zip_buffer.seek(0)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M")
        sponsor_str = cls._safe_filename(task.sponsor_name or task.target_identifier)
        zip_filename = f"fxtdm_task_{task.id}_{sponsor_str}_proof_{timestamp}.zip"

        return zip_buffer, zip_filename


task_report_service = TaskReportService()
