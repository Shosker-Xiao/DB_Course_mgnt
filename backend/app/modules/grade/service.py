from __future__ import annotations

from app.core.errors import AppError
from app.core.permissions import Actor, ensure_section_scope
from app.db.uow import uow
from app.modules.grade import repository as repo
from app.modules.grade.schemas import CorrectionIn, ReviewIn, ScoreSaveIn


class GradeService:
    def list_scores(self, actor: Actor, section_id: int, page: int, page_size: int):
        actor.require("score.entry", "score.review", "score.publish")
        with uow(actor) as conn:
            ensure_section_scope(conn, actor, section_id)
            rows, total = repo.list_scores(conn, section_id, page, page_size)
            summary = repo.section_score_summary(conn, section_id)
        return rows, total, summary

    def save(self, actor: Actor, section_id: int, enrollment_id: int, payload: ScoreSaveIn):
        actor.require("score.entry")
        with uow(actor) as conn:
            ensure_section_scope(conn, actor, section_id)
            row = repo.save_score(conn, section_id, enrollment_id, payload.usual,
                                  payload.final, actor.account_id)
            if not row:
                row = repo.score_detail(conn, enrollment_id)
        if not row:
            return {"enrollment_id": enrollment_id}
        return {
            "enrollment_id": row.get("选课号", enrollment_id),
            "usual": row.get("平时成绩", row.get("usual")),
            "final": row.get("期末成绩", row.get("final")),
            "total": row.get("总评", row.get("total")),
            "gpa": row.get("绩点", row.get("gpa")),
            "status": row.get("状态", row.get("status")),
        }

    def submit(self, actor: Actor, section_id: int) -> int:
        actor.require("score.entry")
        with uow(actor) as conn:
            ensure_section_scope(conn, actor, section_id)
            return repo.submit_scores(conn, section_id, actor.account_id)

    def review(self, actor: Actor, section_id: int, payload: ReviewIn) -> int:
        actor.require("score.review")
        with uow(actor) as conn:
            ensure_section_scope(conn, actor, section_id)
            if actor.current_role == "affairs":
                return repo.review_affairs(conn, section_id, payload.approve,
                                           payload.comment, actor.account_id)
            return repo.review_teacher(conn, section_id, payload.approve,
                                       payload.comment, actor.account_id)

    def publish(self, actor: Actor, section_id: int) -> int:
        actor.require("score.publish")
        with uow(actor) as conn:
            return repo.publish_scores(conn, section_id, actor.account_id)

    def request_publish(self, actor: Actor, section_id: int) -> int:
        actor.require("score.entry")
        with uow(actor) as conn:
            ensure_section_scope(conn, actor, section_id)
            return repo.request_publish(conn, section_id, actor.account_id)

    def my_grades(self, actor: Actor, semester_id: str | None) -> dict:
        actor.require("score.view_self")
        if not actor.student_id:
            raise AppError("AUTH_FORBIDDEN", 403, "只有学生有成绩单")
        with uow(actor) as conn:
            rows = repo.my_grades(conn, actor.student_id, semester_id)
            gpa = repo.gpa(conn, actor.student_id, semester_id)
            credits = repo.credits(conn, actor.student_id, semester_id)
            overall_gpa = repo.gpa(conn, actor.student_id, None)
        return {"rows": rows, "gpa": gpa, "overall_gpa": overall_gpa, **credits}

    def request_correction(self, actor: Actor, enrollment_id: int, payload: CorrectionIn) -> int:
        actor.require("score.entry", "score.review")
        with uow(actor) as conn:
            return repo.request_correction(conn, enrollment_id, payload.new_total,
                                           payload.reason, actor.account_id)

    def distribution(self, actor: Actor, section_id: int | None, semester_id: str | None):
        actor.require("stats.view")
        with uow(actor) as conn:
            return repo.distribution(conn, section_id, semester_id)
