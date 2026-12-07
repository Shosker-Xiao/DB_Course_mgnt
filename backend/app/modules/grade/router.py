from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.deps import get_actor, require_csrf
from app.core.permissions import Actor
from app.modules.grade.schemas import CorrectionIn, ReviewIn, ScoreSaveIn
from app.modules.grade.service import GradeService

router = APIRouter(tags=["成绩"])
service = GradeService()


@router.get("/sections/{section_id}/scores")
def list_scores(section_id: int, page: int = 1, page_size: int = 100,
                actor: Actor = Depends(get_actor)):
    rows, total, summary = service.list_scores(actor, section_id, page, page_size)
    pages = (total + page_size - 1) // page_size if page_size else 0
    return {"data": rows, "summary": summary,
            "meta": {"page": page, "page_size": page_size, "total": total, "pages": pages}}


@router.put("/sections/{section_id}/scores/{enrollment_id}",
            dependencies=[Depends(require_csrf)])
def save_score(section_id: int, enrollment_id: int, payload: ScoreSaveIn,
               actor: Actor = Depends(get_actor)):
    return {"data": service.save(actor, section_id, enrollment_id, payload)}


@router.post("/sections/{section_id}/scores/submit", dependencies=[Depends(require_csrf)])
def submit_scores(section_id: int, actor: Actor = Depends(get_actor)):
    return {"data": {"count": service.submit(actor, section_id)}}


@router.post("/sections/{section_id}/scores/review", dependencies=[Depends(require_csrf)])
def review_scores(section_id: int, payload: ReviewIn, actor: Actor = Depends(get_actor)):
    return {"data": {"count": service.review(actor, section_id, payload)}}


@router.post("/sections/{section_id}/scores/publish", dependencies=[Depends(require_csrf)])
def publish_scores(section_id: int, actor: Actor = Depends(get_actor)):
    return {"data": {"count": service.publish(actor, section_id)}}


@router.post("/sections/{section_id}/scores/publish-request",
             dependencies=[Depends(require_csrf)])
def request_publish(section_id: int, actor: Actor = Depends(get_actor)):
    return {"data": {"approval_id": service.request_publish(actor, section_id)}}


@router.get("/me/grades")
def my_grades(semester_id: str | None = None, actor: Actor = Depends(get_actor)):
    return {"data": service.my_grades(actor, semester_id)}


@router.post("/scores/{enrollment_id}/corrections", status_code=201,
             dependencies=[Depends(require_csrf)])
def request_correction(enrollment_id: int, payload: CorrectionIn,
                       actor: Actor = Depends(get_actor)):
    return {"data": {"approval_id": service.request_correction(actor, enrollment_id, payload)}}
