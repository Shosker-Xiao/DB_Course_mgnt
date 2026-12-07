from __future__ import annotations

from app.core.errors import AppError
from app.core.permissions import Actor
from app.db.uow import uow
from app.modules.approval import repository as repo
from app.modules.approval.schemas import ApprovalActionIn


class ApprovalService:
    def pending(self, actor: Actor, page: int, page_size: int,
                business_type: str | None = None):
        actor.require("section.approve", "score.publish", "audit.view", "score.review")
        with uow(actor) as conn:
            rows, total = repo.pending(conn, page, page_size, business_type)
        return rows, total

    def detail(self, actor: Actor, approval_id: int):
        actor.require("section.approve", "score.publish", "audit.view", "score.review")
        with uow(actor) as conn:
            return repo.detail(conn, approval_id)

    def act(self, actor: Actor, approval_id: int, payload: ApprovalActionIn):
        actor.require("section.approve", "score.publish")
        with uow(actor) as conn:
            existing = repo.detail(conn, approval_id)
            if existing["submitter_id"] == actor.account_id:
                raise AppError("APPROVAL_SELF", 403, "不能审批自己提交的单据")
            repo.act(conn, approval_id, actor.account_id, payload.action, payload.comment)
            return repo.detail(conn, approval_id)
