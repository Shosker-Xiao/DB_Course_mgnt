from __future__ import annotations

from app.core.errors import AppError
from app.core.permissions import Actor
from app.db.uow import uow
from app.modules.plan import repository as repo
from app.modules.plan.schemas import PlanCourseIn, PlanIn


class PlanService:
    def my_plan(self, actor: Actor) -> dict:
        actor.require("plan.view")
        if not actor.student_id:
            raise AppError("AUTH_FORBIDDEN", 403, "只有学生有培养方案")
        with uow(actor) as conn:
            return repo.my_plan(conn, actor.student_id)

    def list_plans(self, actor: Actor, page: int, page_size: int):
        actor.require("plan.manage")
        with uow(actor) as conn:
            rows, total = repo.list_plans(conn, page, page_size)
        return rows, total

    def create_plan(self, actor: Actor, payload: PlanIn) -> int:
        actor.require("plan.manage")
        with uow(actor) as conn:
            return repo.create_plan(conn, payload.major_id, payload.grade,
                                    payload.version, payload.total_credits)

    def add_course(self, actor: Actor, plan_id: int, payload: PlanCourseIn) -> None:
        actor.require("plan.manage")
        with uow(actor) as conn:
            repo.add_course(conn, plan_id, payload.course_id, payload.term,
                            payload.attribute, payload.credit)

    def publish(self, actor: Actor, plan_id: int) -> None:
        actor.require("plan.manage")
        with uow(actor) as conn:
            repo.publish(conn, plan_id)
