from __future__ import annotations

from app.core.permissions import Actor
from app.db.uow import uow
from app.modules.search import repository as repo


class SearchService:
    def search(self, actor: Actor, *, keyword: str | None, college_id: str | None,
               nature: str | None, semester_id: str | None, sort: str | None,
               page: int, page_size: int):
        actor.require("course.view")
        with uow(actor) as conn:
            rows, total = repo.search(conn, keyword, college_id, nature, semester_id,
                                      sort, page, page_size)
        return rows, total

    def compare(self, actor: Actor, course_ids: list[str], semester_id: str | None = None):
        actor.require("course.view")
        with uow(actor) as conn:
            return repo.compare(conn, course_ids, semester_id)
