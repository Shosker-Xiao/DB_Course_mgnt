from __future__ import annotations

import io
from datetime import datetime

from docx import Document
from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from sqlalchemy.engine import Connection

from app.db.procs import exec_multi, query_all, query_one


def import_students(conn: Connection, rows: list[dict], operator: int) -> dict:
    import json
    payload = json.dumps(rows, ensure_ascii=False)
    sets = exec_multi(conn, "EXEC dbo.sp_ImportStudents @RowsJson=:json, @操作人=:aid",
                      {"json": payload, "aid": operator})
    summary = sets[0][0] if sets and sets[0] else {}
    errors = sets[1] if len(sets) > 1 else []
    return {"summary": summary, "errors": errors}


def export_students_rows(conn: Connection) -> list[dict]:
    return query_all(conn, """
        SELECT st.学号, st.姓名, st.性别, st.班号, st.入学年份, st.学籍状态,
               st.手机, st.邮箱, m.专业名, co.学院名
        FROM dbo.学生 st
        JOIN dbo.班级 cl ON cl.班号=st.班号
        JOIN dbo.专业 m ON m.专业号=cl.专业号
        JOIN dbo.学院 co ON co.学院号=m.学院号
        ORDER BY st.学号
    """)


def section_info(conn: Connection, section_id: int) -> dict | None:
    return query_one(conn, """
        SELECT s.教学班号, c.课程号, c.课程名, c.学分, s.学期号, t.姓名 AS 教师,
               s.上课时间, s.上课地点
        FROM dbo.教学班 s
        JOIN dbo.课程 c ON c.课程号=s.课程号
        LEFT JOIN dbo.教师 t ON t.工号=s.主讲工号
        WHERE s.教学班号=:sid
    """, {"sid": section_id})


def section_scores(conn: Connection, section_id: int) -> list[dict]:
    return query_all(conn, """
        SELECT st.学号, st.姓名, st.班号, g.平时成绩, g.期末成绩, g.总评, g.绩点,
               ISNULL(g.状态, N'未录入') AS 状态
        FROM dbo.选课 e
        JOIN dbo.学生 st ON st.学号=e.学号
        LEFT JOIN dbo.成绩 g ON g.选课号=e.选课号
        WHERE e.教学班号=:sid AND e.状态=N'已选'
        ORDER BY st.学号
    """, {"sid": section_id})


def students_xlsx(rows: list[dict]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "学生名单"
    headers = ["学号", "姓名", "性别", "班号", "入学年份", "学籍状态", "手机", "邮箱", "专业", "学院"]
    ws.append(headers)
    fill = PatternFill("solid", fgColor="1F3B63")
    for cell in ws[1]:
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center")
    for row in rows:
        ws.append([row["学号"], row["姓名"], row["性别"], row["班号"], row["入学年份"],
                   row["学籍状态"], row["手机"], row["邮箱"], row["专业名"], row["学院名"]])
    for idx, width in enumerate([12, 12, 6, 12, 10, 10, 14, 24, 20, 16], start=1):
        ws.column_dimensions[ws.cell(row=1, column=idx).column_letter].width = width
    ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def grades_docx(section: dict, rows: list[dict]) -> bytes:
    doc = Document()
    doc.add_heading("课程成绩单", level=1)
    doc.add_paragraph(
        f"课程：{section['课程名']}（{section['课程号']}）  学期：{section['学期号']}\n"
        f"教学班：{section['教学班号']}  教师：{section.get('教师') or '-'}  "
        f"上课时间：{section['上课时间']}  地点：{section['上课地点']}"
    )
    table = doc.add_table(rows=1, cols=7)
    table.style = "Light Grid Accent 1"
    for idx, title in enumerate(["学号", "姓名", "班号", "平时", "期末", "总评", "绩点"]):
        table.rows[0].cells[idx].text = title
    for row in rows:
        cells = table.add_row().cells
        for idx, key in enumerate(["学号", "姓名", "班号", "平时成绩", "期末成绩", "总评", "绩点"]):
            value = row.get(key)
            cells[idx].text = "-" if value is None else str(value)
    doc.add_paragraph(f"导出时间：{datetime.now():%Y-%m-%d %H:%M}")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def template_xlsx() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "学生导入模板"
    headers = ["学号", "姓名", "性别", "班号", "入学年份", "手机", "邮箱"]
    ws.append(headers)
    ws.append(["2026990001", "示例学生", "男", "2026CS0001", 2026, "13800009999", "demo@stu.edu.cn"])
    for cell in ws[1]:
        cell.font = Font(bold=True)
    for idx, width in enumerate([14, 14, 8, 14, 12, 16, 26], start=1):
        ws.column_dimensions[ws.cell(row=1, column=idx).column_letter].width = width
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def import_courses(conn: Connection, rows: list[dict], operator: int) -> dict:
    import json
    payload = json.dumps(rows, ensure_ascii=False)
    sets = exec_multi(conn, "EXEC dbo.sp_ImportCourses @CoursesJson=:json, @操作人=:aid",
                      {"json": payload, "aid": operator})
    summary = sets[0][0] if sets and sets[0] else {}
    errors = sets[1] if len(sets) > 1 else []
    return {"summary": summary, "errors": errors}


def export_courses_rows(conn: Connection) -> list[dict]:
    return query_all(conn, """
        SELECT c.课程号, c.课程名, c.学分, c.学时, c.课程性质, c.开课学院号,
               co.学院名, c.是否开设
        FROM dbo.课程 c
        JOIN dbo.学院 co ON co.学院号 = c.开课学院号
        ORDER BY c.课程号
    """)


def courses_xml(rows: list[dict]) -> bytes:
    from lxml import etree
    root = etree.Element("courses")
    for r in rows:
        etree.SubElement(root, "course", code=str(r["课程号"]), name=str(r["课程名"]),
                         credit=str(r["学分"]), hours=str(r["学时"]),
                         nature=str(r["课程性质"]), college=str(r["开课学院号"]))
    return etree.tostring(root, pretty_print=True, xml_declaration=True,
                          encoding="utf-8")
