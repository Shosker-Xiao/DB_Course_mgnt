from __future__ import annotations

from datetime import datetime

from app.core.permissions import Actor
from app.db.uow import uow
from app.modules.audit import repository as repo


class AuditService:
    def search(self, actor: Actor, *, account_id: int | None, module: str | None,
               action: str | None, start: datetime | None, end: datetime | None,
               result: str | None, page: int, page_size: int):
        actor.require("audit.view")
        with uow(actor) as conn:
            rows, total = repo.search(conn, account_id=account_id, module=module,
                                      action=action, start=start, end=end, result=result,
                                      page=page, size=page_size)
        return rows, total

    def stats(self, actor: Actor, days: int = 7) -> dict:
        actor.require("audit.view")
        with uow(actor) as conn:
            return repo.stats(conn, days)

    def login_logs(self, actor: Actor, *, username: str | None, result: str | None,
                   start: datetime | None, end: datetime | None,
                   page: int, page_size: int):
        actor.require("audit.view")
        with uow(actor) as conn:
            rows, total = repo.login_logs(conn, username=username, result=result,
                                          start=start, end=end, page=page, size=page_size)
        return rows, total
