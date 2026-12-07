from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.deps import get_actor, require_csrf
from app.core.permissions import Actor
from app.modules.nlq.schemas import NLQIn
from app.modules.nlq.service import NLQService

router = APIRouter(tags=["自然语言查询"])
service = NLQService()


@router.post("/nlq/query", dependencies=[Depends(require_csrf)])
def query(payload: NLQIn, actor: Actor = Depends(get_actor)):
    return {"data": service.ask(actor, payload.text)}


@router.get("/nlq/examples")
def examples(actor: Actor = Depends(get_actor)):
    return {"data": service.examples()}
