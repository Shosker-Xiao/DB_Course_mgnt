from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.deps import get_actor, require_csrf
from app.core.permissions import Actor
from app.modules.plan.schemas import PlanCourseIn, PlanIn
from app.modules.plan.service import PlanService

router = APIRouter(tags=["培养方案"])
service = PlanService()


@router.get("/me/plan")
def my_plan(actor: Actor = Depends(get_actor)):
    return {"data": service.my_plan(actor)}


@router.get("/plans")
def list_plans(page: int = 1, page_size: int = 20, actor: Actor = Depends(get_actor)):
    rows, total = service.list_plans(actor, page, page_size)
    pages = (total + page_size - 1) // page_size if page_size else 0
    return {"data": rows, "meta": {"page": page, "page_size": page_size,
                                   "total": total, "pages": pages}}


@router.post("/plans", status_code=201, dependencies=[Depends(require_csrf)])
def create_plan(payload: PlanIn, actor: Actor = Depends(get_actor)):
    return {"data": {"plan_id": service.create_plan(actor, payload)}}


@router.post("/plans/{plan_id}/courses", status_code=201,
             dependencies=[Depends(require_csrf)])
def add_course(plan_id: int, payload: PlanCourseIn, actor: Actor = Depends(get_actor)):
    service.add_course(actor, plan_id, payload)
    return {"data": {"ok": True}}


@router.post("/plans/{plan_id}/publish", dependencies=[Depends(require_csrf)])
def publish(plan_id: int, actor: Actor = Depends(get_actor)):
    service.publish(actor, plan_id)
    return {"data": {"ok": True}}
