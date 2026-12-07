from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.deps import get_actor, require_csrf
from app.core.permissions import Actor
from app.modules.ta.schemas import TAIn
from app.modules.ta.service import TAService

router = APIRouter(tags=["助教"])
service = TAService()


@router.get("/sections/{section_id}/tas")
def list_tas(section_id: int, actor: Actor = Depends(get_actor)):
    return {"data": service.list_tas(actor, section_id)}


@router.post("/sections/{section_id}/tas", status_code=201,
             dependencies=[Depends(require_csrf)])
def assign_ta(section_id: int, payload: TAIn, actor: Actor = Depends(get_actor)):
    service.assign(actor, section_id, payload)
    return {"data": {"ok": True}}


@router.delete("/sections/{section_id}/tas/{student_id}",
               dependencies=[Depends(require_csrf)])
def revoke_ta(section_id: int, student_id: str, actor: Actor = Depends(get_actor)):
    service.revoke(actor, section_id, student_id)
    return {"data": {"ok": True}}


@router.get("/me/ta-sections")
def my_sections(actor: Actor = Depends(get_actor)):
    return {"data": service.my_sections(actor)}
