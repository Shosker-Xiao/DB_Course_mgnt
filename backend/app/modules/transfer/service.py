from __future__ import annotations

import io

from openpyxl import load_workbook

from app.core.config import settings
from app.core.errors import AppError
from app.core.permissions import Actor, ensure_section_scope
from app.db.uow import uow
from app.modules.transfer import repository as repo

REQUIRED_HEADERS = ["学号", "姓名", "性别", "班号", "入学年份"]


class TransferService:
    def import_students(self, actor: Actor, filename: str | None, data: bytes) -> dict:
        actor.require("data.import")
        if not filename or not filename.lower().endswith(".xlsx"):
            raise AppError("VALIDATION_ERROR", 422, "只支持 .xlsx 文件")
        if len(data) > settings.import_max_bytes:
            raise AppError("IMPORT_TOO_LARGE", 413, "文件超过 10 MB")
        try:
            wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True, keep_links=False)
        except Exception as exc:
            raise AppError("VALIDATION_ERROR", 422, "无法读取 Excel 文件") from exc
        ws = wb.active
        rows_iter = ws.iter_rows(values_only=True)
        try:
            headers = [str(x).strip() if x is not None else "" for x in next(rows_iter)]
        except StopIteration as exc:
            raise AppError("VALIDATION_ERROR", 422, "工作表为空") from exc
        missing = [h for h in REQUIRED_HEADERS if h not in headers]
        if missing:
            raise AppError("VALIDATION_ERROR", 422, f"缺少表头：{', '.join(missing)}",
                           {"fields": {h: "缺少列" for h in missing}})
        index = {h: i for i, h in enumerate(headers)}
        parsed: list[dict] = []
        for row_no, row in enumerate(rows_iter, start=2):
            if row is None or all(v is None for v in row):
                continue
            if len(parsed) >= settings.import_max_rows:
                raise AppError("IMPORT_TOO_LARGE", 413, "行数超过上限")
            current_row = row
            def cell(name: str, _row=current_row):
                i = index.get(name)
                return _row[i] if i is not None and i < len(_row) else None
            year = cell("入学年份")
            try:
                year_value = int(year) if year not in (None, "") else None
            except (TypeError, ValueError):
                year_value = None
            parsed.append({
                "row": row_no,
                "学号": str(cell("学号") or "").strip(),
                "姓名": str(cell("姓名") or "").strip(),
                "性别": str(cell("性别") or "").strip(),
                "班号": str(cell("班号") or "").strip(),
                "入学年份": year_value,
                "手机": str(cell("手机") or "").strip() or None,
                "邮箱": str(cell("邮箱") or "").strip() or None,
            })
        if not parsed:
            raise AppError("VALIDATION_ERROR", 422, "没有可导入的数据行")
        with uow(actor) as conn:
            result = repo.import_students(conn, parsed, actor.account_id)
        summary = result["summary"]
        errors = [{
            "row": e["行号"], "column": e["列名"], "value": e["值"], "reason": e["原因"],
        } for e in result["errors"]]
        failed_rows = len({e["row"] for e in errors})
        return {
            "total": summary.get("总数", len(parsed)),
            "succeeded": summary.get("成功数", 0),
            "updated": summary.get("更新数", 0),
            "failed": summary.get("失败数", failed_rows),
            "errors": errors,
        }

    def export_students(self, actor: Actor) -> tuple[bytes, str]:
        actor.require("data.export")
        with uow(actor) as conn:
            rows = repo.export_students_rows(conn)
        return repo.students_xlsx(rows), "学生名单.xlsx"

    def export_grades(self, actor: Actor, section_id: int, fmt: str) -> tuple[bytes, str, str]:
        actor.require("data.export")
        if fmt not in ("docx", "xlsx"):
            raise AppError("VALIDATION_ERROR", 422, "仅支持 docx / xlsx")
        with uow(actor) as conn:
            ensure_section_scope(conn, actor, section_id)
            section = repo.section_info(conn, section_id)
            rows = repo.section_scores(conn, section_id)
        if not section:
            raise AppError("NOT_FOUND", 404, "教学班不存在")
        if fmt == "docx":
            return (repo.grades_docx(section, rows),
                    f"成绩单_{section['课程名']}.docx",
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        # xlsx 复用统计导出思路：简单二维表
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.title = "成绩单"
        ws.append(["学号", "姓名", "班号", "平时", "期末", "总评", "绩点", "状态"])
        for r in rows:
            ws.append([r["学号"], r["姓名"], r["班号"], r["平时成绩"], r["期末成绩"],
                       r["总评"], r["绩点"], r["状态"]])
        buf = io.BytesIO()
        wb.save(buf)
        return (buf.getvalue(), f"成绩单_{section['课程名']}.xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    def template(self) -> bytes:
        return repo.template_xlsx()

    # ---------- 课程 XML 导入 / 导出 ----------

    COURSE_ATTRS = ("code", "name", "credit", "hours", "nature", "college")

    def import_courses(self, actor: Actor, filename: str | None, data: bytes) -> dict:
        actor.require("data.import")
        if not filename or not filename.lower().endswith(".xml"):
            raise AppError("VALIDATION_ERROR", 422, "只支持 .xml 文件")
        if len(data) > settings.import_max_bytes:
            raise AppError("IMPORT_TOO_LARGE", 413, "文件超过 10 MB")
        try:
            from lxml import etree
            if b"<!DOCTYPE" in data.upper():
                raise ValueError("DOCTYPE is not allowed")
            parser = etree.XMLParser(resolve_entities=False, no_network=True,
                                     load_dtd=False, huge_tree=False)
            root = etree.fromstring(data, parser=parser)
        except Exception as exc:
            raise AppError("VALIDATION_ERROR", 422, "无法解析 XML 文件（需要 <courses> 根节点）") from exc
        parsed: list[dict] = []
        for row_no, node in enumerate(root.iter("course"), start=1):
            if len(parsed) >= settings.import_max_rows:
                raise AppError("IMPORT_TOO_LARGE", 413, "行数超过上限")

            current_node = node
            def attr(name: str, _node=current_node) -> str | None:
                value = _node.get(name)
                return str(value).strip() if value is not None and str(value).strip() else None

            credit_raw, hours_raw = attr("credit"), attr("hours")
            try:
                credit = float(credit_raw) if credit_raw is not None else None
            except ValueError:
                credit = None
            try:
                hours = int(float(hours_raw)) if hours_raw is not None else None
            except ValueError:
                hours = None
            parsed.append({
                "row": row_no,
                "课程号": (attr("code") or "").strip(),
                "课程名": (attr("name") or "").strip(),
                "学分": credit,
                "学时": hours,
                "课程性质": attr("nature") or "",
                "开课学院号": attr("college") or "",
            })
        if not parsed:
            raise AppError("VALIDATION_ERROR", 422, "没有可导入的 <course> 记录")
        with uow(actor) as conn:
            result = repo.import_courses(conn, parsed, actor.account_id)
        summary = result["summary"]
        errors = [{
            "row": e["行号"], "column": e["列名"], "value": e["值"], "reason": e["原因"],
        } for e in result["errors"]]
        failed_rows = len({e["row"] for e in errors})
        return {
            "total": summary.get("总数", len(parsed)),
            "succeeded": summary.get("成功数", 0),
            "inserted": summary.get("新增数", 0),
            "updated": summary.get("更新数", 0),
            "failed": summary.get("失败数", failed_rows),
            "errors": errors,
        }

    def export_courses(self, actor: Actor) -> bytes:
        actor.require("data.export")
        with uow(actor) as conn:
            rows = repo.export_courses_rows(conn)
        return repo.courses_xml(rows)
