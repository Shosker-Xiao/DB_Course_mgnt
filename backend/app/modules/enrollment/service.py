from __future__ import annotations

from app.core.errors import AppError
from app.core.permissions import Actor, ensure_section_scope
from app.db.uow import uow
from app.modules.enrollment import repository as repo


class EnrollmentService:
    def select(self, actor: Actor, section_id: int) -> dict:
        if actor.current_role == "ta":
            raise AppError("AUTH_FORBIDDEN", 403, "请切换为学生身份后再选课或退课")
        actor.require("enroll.select")
        if not actor.student_id:
            raise AppError("AUTH_FORBIDDEN", 403, "只有学生可以选课")
        with uow(actor) as conn:
            row = repo.select_course(conn, actor.student_id, section_id, actor.account_id)
        return {
            "enrollment_id": row.get("选课号"),
            "section_id": row.get("教学班号"),
            "course_id": row.get("课程号"),
            "course_name": row.get("课程名"),
            "teacher": row.get("教师姓名"),
            "time": row.get("上课时间"),
            "location": row.get("上课地点"),
            "capacity": row.get("容量"),
            "selected": row.get("已选人数"),
        }

    def drop(self, actor: Actor, enrollment_id: int) -> dict:
        if actor.current_role == "ta":
            raise AppError("AUTH_FORBIDDEN", 403, "请切换为学生身份后再选课或退课")
        actor.require("enroll.drop")
        if not actor.student_id:
            raise AppError("AUTH_FORBIDDEN", 403, "只有学生可以退课")
        with uow(actor) as conn:
            owner = repo.enrollment_owner(conn, enrollment_id)
            if not owner:
                raise AppError("NOT_FOUND", 404, "选课记录不存在")
            if owner["学号"] != actor.student_id:
                raise AppError("AUTH_FORBIDDEN", 403, "只能退本人课程")
            repo.drop_course(conn, actor.student_id, enrollment_id, actor.account_id)
        return {"enrollment_id": enrollment_id, "status": "已退"}

    def my_schedule(self, actor: Actor, semester_id: str | None) -> list[dict]:
        actor.require("enroll.select", "enroll.view_section")
        if not actor.student_id:
            raise AppError("AUTH_FORBIDDEN", 403, "只有学生有课表")
        with uow(actor) as conn:
            return repo.my_schedule(conn, actor.student_id, semester_id)

    def roster(self, actor: Actor, section_id: int) -> list[dict]:
        actor.require("enroll.view_section")
        with uow(actor) as conn:
            ensure_section_scope(conn, actor, section_id)
            return repo.roster(conn, section_id, ta_view=actor.current_role == "ta")

    def request_special(self, actor: Actor, section_id: int, reason: str,
                        idempotency_key: str | None = None) -> dict:
        if actor.current_role == "ta":
            raise AppError("AUTH_FORBIDDEN", 403, "请切换为学生身份后再选课或退课")
        actor.require("enroll.select")
        if not actor.student_id:
            raise AppError("AUTH_FORBIDDEN", 403, "只有学生可以申请特殊选课")
        with uow(actor) as conn:
            approval_id, status = repo.special_enroll(
                conn, actor.student_id, section_id, reason, actor.account_id, idempotency_key)
        return {"approval_id": approval_id, "status": status}
