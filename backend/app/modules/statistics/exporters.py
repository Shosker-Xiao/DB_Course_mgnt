from __future__ import annotations

import io
from datetime import datetime

from docx import Document
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill


def export_courses_xlsx(rows: list[dict], semester_id: str) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "课程统计"
    headers = ["课程号", "课程名", "学分", "课程性质", "开课学院", "教学班数",
               "选课人数", "平均分", "及格率(%)"]
    ws.append(headers)
    fill = PatternFill("solid", fgColor="1F3B63")
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center")
    for row in rows:
        ws.append([row.get("课程号"), row.get("课程名"), row.get("学分"),
                   row.get("课程性质"), row.get("开课学院"), row.get("教学班数"),
                   row.get("选课人数"), row.get("平均分"), row.get("及格率")])
    widths = [12, 28, 8, 10, 16, 10, 10, 10, 12]
    for idx, width in enumerate(widths, start=1):
        ws.column_dimensions[ws.cell(row=1, column=idx).column_letter].width = width
    ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def export_college_docx(rows: list[dict], semester_id: str) -> bytes:
    doc = Document()
    doc.add_heading("课程管理系统 · 学院统计报表", level=1)
    doc.add_paragraph(f"学期：{semester_id}    生成时间：{datetime.now():%Y-%m-%d %H:%M}")
    table = doc.add_table(rows=1, cols=5)
    table.style = "Light Grid Accent 1"
    for idx, title in enumerate(["层级", "名称", "选课人数", "平均分", "及格率(%)"]):
        table.rows[0].cells[idx].text = title
    for row in rows:
        cells = table.add_row().cells
        cells[0].text = str(row.get("层级") or "")
        cells[1].text = str(row.get("名称") or "")
        cells[2].text = str(row.get("选课人数") or 0)
        cells[3].text = str(row.get("平均分") or "-")
        cells[4].text = str(row.get("及格率") or "-")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
