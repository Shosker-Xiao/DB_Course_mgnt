from __future__ import annotations

from app.core.errors import AppError
from app.core.permissions import Actor, ensure_section_scope
from app.db.uow import uow
from app.modules.ta import repository as repo
from app.modules.ta.schemas import TAIn


class TAService:
    def assign(self, actor: Actor, section_id: int, payload: TAIn) -> None:
        actor.require("ta.assign")
        with uow(actor) as conn:
            ensure_section_scope(conn, actor, section_id)
            repo.assign(conn, section_id, payload.student_id, actor.account_id, payload.duty)

    def revoke(self, actor: Actor, section_id: int, student_id: str) -> None:
        actor.require("ta.assign")
        with uow(actor) as conn:
            ensure_section_scope(conn, actor, section_id)
            repo.revoke(conn, section_id, student_id)

    def list_tas(self, actor: Actor, section_id: int) -> list[dict]:
        actor.require("ta.assign", "enroll.view_section")
        with uow(actor) as conn:
            ensure_section_scope(conn, actor, section_id)
            return repo.list_tas(conn, section_id)

    def my_sections(self, actor: Actor) -> list[dict]:
        if not actor.student_id:
            raise AppError("AUTH_FORBIDDEN", 403, "只有学生可以担任助教")
        with uow(actor) as conn:
            return repo.my_sections(conn, actor.student_id)
