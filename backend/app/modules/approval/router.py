from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.deps import get_actor, require_csrf
from app.core.permissions import Actor
from app.modules.approval.schemas import ApprovalActionIn
from app.modules.approval.service import ApprovalService

router = APIRouter(tags=["审批"])
service = ApprovalService()


@router.get("/approvals")
def pending(business_type: str | None = None, page: int = 1, page_size: int = 20,
            actor: Actor = Depends(get_actor)):
    rows, total = service.pending(actor, page, page_size, business_type)
    pages = (total + page_size - 1) // page_size if page_size else 0
    return {"data": rows, "meta": {"page": page, "page_size": page_size,
                                   "total": total, "pages": pages}}


@router.get("/approvals/{approval_id}")
def detail(approval_id: int, actor: Actor = Depends(get_actor)):
    return {"data": service.detail(actor, approval_id)}


@router.post("/approvals/{approval_id}/actions", dependencies=[Depends(require_csrf)])
def act(approval_id: int, payload: ApprovalActionIn, actor: Actor = Depends(get_actor)):
    return {"data": service.act(actor, approval_id, payload)}
