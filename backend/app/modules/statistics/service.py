from __future__ import annotations

from app.core.errors import AppError
from app.core.permissions import Actor, ensure_section_scope
from app.db.uow import uow
from app.modules.statistics import exporters
from app.modules.statistics import repository as repo


class StatisticsService:
    def course_stats(self, actor: Actor, semester_id: str | None, college_id: str | None):
        actor.require("stats.view")
        with uow(actor) as conn:
            if not semester_id:
                current = repo.query_one(conn, "SELECT TOP (1) 学期号 FROM dbo.学期 WHERE 是否当前=1")
                semester_id = current["学期号"] if current else ""
            if actor.current_role == "student":
                college_id = actor.college_id
            rows, distribution = repo.course_stats(conn, semester_id, college_id)
        return {"semester_id": semester_id, "rows": rows, "distribution": distribution}

    def teacher_workload(self, actor: Actor, semester_id: str | None):
        actor.require("stats.view")
        if actor.current_role in ("student", "ta"):
            raise AppError("AUTH_FORBIDDEN", 403, "学生无权查看教师工作量")
        with uow(actor) as conn:
            if not semester_id:
                current = repo.query_one(conn, "SELECT TOP (1) 学期号 FROM dbo.学期 WHERE 是否当前=1")
                semester_id = current["学期号"] if current else ""
            rows = repo.teacher_workload(conn, semester_id)
        return rows

    def drill_college(self, actor: Actor, college_id: str, semester_id: str | None):
        actor.require("stats.view")
        if actor.current_role == "student" and actor.college_id and college_id != actor.college_id:
            raise AppError("AUTH_FORBIDDEN", 403, "只能查看本学院统计")
        with uow(actor) as conn:
            if not semester_id:
                current = repo.query_one(conn, "SELECT TOP (1) 学期号 FROM dbo.学期 WHERE 是否当前=1")
                semester_id = current["学期号"] if current else ""
            rows = repo.college_drill(conn, semester_id, college_id)
        return {"semester_id": semester_id, "rows": rows}

    def section_distribution(self, actor: Actor, section_id: int, semester_id: str | None = None):
        actor.require("stats.view")
        with uow(actor) as conn:
            ensure_section_scope(conn, actor, section_id)
            from app.modules.grade.repository import distribution
            return distribution(conn, section_id=section_id, semester_id=semester_id)

    def overview(self, actor: Actor, semester_id: str | None):
        with uow(actor) as conn:
            if not semester_id:
                current = repo.query_one(conn, "SELECT TOP (1) 学期号 FROM dbo.学期 WHERE 是否当前=1")
                semester_id = current["学期号"] if current else ""
            return repo.overview(conn, semester_id)

    def export(self, actor: Actor, kind: str, semester_id: str | None,
               college_id: str | None) -> tuple[bytes, str, str]:
        actor.require("data.export")
        with uow(actor) as conn:
            if not semester_id:
                current = repo.query_one(conn, "SELECT TOP (1) 学期号 FROM dbo.学期 WHERE 是否当前=1")
                semester_id = current["学期号"] if current else ""
            if kind == "courses":
                rows, _ = repo.course_stats(conn, semester_id, college_id)
                data = exporters.export_courses_xlsx(rows, semester_id)
                return data, f"课程统计_{semester_id}.xlsx", (
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            if kind == "colleges":
                rows = repo.college_drill(conn, semester_id, college_id)
                data = exporters.export_college_docx(rows, semester_id)
                return data, f"学院统计_{semester_id}.docx", (
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        raise AppError("VALIDATION_ERROR", 422, "不支持的导出类型")
