from __future__ import annotations

from app.core.errors import AppError
from app.core.permissions import Actor
from app.db.uow import uow
from app.modules.recommend import repository as repo


class RecommendService:
    def for_student(self, actor: Actor, limit: int = 6) -> list[dict]:
        actor.require("enroll.select")
        if not actor.student_id:
            raise AppError("AUTH_FORBIDDEN", 403, "只有学生可以获得推荐")
        with uow(actor) as conn:
            return repo.for_student(conn, actor.student_id, limit)

    def similar(self, actor: Actor, course_id: str, limit: int = 5) -> list[dict]:
        with uow(actor) as conn:
            return repo.similar(conn, course_id, limit)

    def enrollable(self, actor: Actor, course_id: str, semester_id: str | None = None) -> list[dict]:
        with uow(actor) as conn:
            return repo.enrollable(conn, course_id, semester_id)
