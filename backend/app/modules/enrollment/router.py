from __future__ import annotations

from fastapi import APIRouter, Depends, Header

from app.core.deps import get_actor, require_csrf
from app.core.permissions import Actor
from app.modules.enrollment.schemas import EnrollIn, SpecialEnrollIn
from app.modules.enrollment.service import EnrollmentService

router = APIRouter(tags=["选课"])
service = EnrollmentService()


@router.post("/enrollments", status_code=201, dependencies=[Depends(require_csrf)])
def select_course(payload: EnrollIn, actor: Actor = Depends(get_actor)):
    return {"data": service.select(actor, payload.section_id)}


@router.delete("/enrollments/{enrollment_id}", dependencies=[Depends(require_csrf)])
def drop_course(enrollment_id: int, actor: Actor = Depends(get_actor)):
    return {"data": service.drop(actor, enrollment_id)}


@router.get("/me/enrollments")
def my_enrollments(semester_id: str | None = None, actor: Actor = Depends(get_actor)):
    return {"data": service.my_schedule(actor, semester_id)}


@router.get("/sections/{section_id}/roster")
def roster(section_id: int, actor: Actor = Depends(get_actor)):
    return {"data": service.roster(actor, section_id)}


@router.post("/special-enrollments", status_code=201, dependencies=[Depends(require_csrf)])
def special_enroll(payload: SpecialEnrollIn, actor: Actor = Depends(get_actor),
                   idempotency_key: str | None = Header(default=None, alias="Idempotency-Key",
                                                             max_length=56)):
    key = idempotency_key or payload.idempotency_key
    return {"data": service.request_special(actor, payload.section_id, payload.reason, key)}
