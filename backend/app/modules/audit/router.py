from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends

from app.core.deps import get_actor
from app.core.permissions import Actor
from app.modules.audit.service import AuditService

router = APIRouter(tags=["审计"])
service = AuditService()


@router.get("/audit/logs")
def logs(account_id: int | None = None, module: str | None = None, action: str | None = None,
         start: datetime | None = None, end: datetime | None = None, result: str | None = None,
         page: int = 1, page_size: int = 20, actor: Actor = Depends(get_actor)):
    rows, total = service.search(actor, account_id=account_id, module=module, action=action,
                                 start=start, end=end, result=result, page=page,
                                 page_size=page_size)
    pages = (total + page_size - 1) // page_size if page_size else 0
    return {"data": rows, "meta": {"page": page, "page_size": page_size,
                                   "total": total, "pages": pages}}


@router.get("/audit/stats")
def stats(days: int = 7, actor: Actor = Depends(get_actor)):
    return {"data": service.stats(actor, days)}


@router.get("/audit/login-logs")
def login_logs(username: str | None = None, result: str | None = None,
               start: datetime | None = None, end: datetime | None = None,
               page: int = 1, page_size: int = 20, actor: Actor = Depends(get_actor)):
    rows, total = service.login_logs(actor, username=username, result=result,
                                     start=start, end=end, page=page, page_size=page_size)
    pages = (total + page_size - 1) // page_size if page_size else 0
    return {"data": rows, "meta": {"page": page, "page_size": page_size,
                                   "total": total, "pages": pages}}
