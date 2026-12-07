from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.deps import get_actor
from app.core.permissions import Actor
from app.modules.recommend.service import RecommendService

router = APIRouter(tags=["推荐"])
service = RecommendService()


@router.get("/me/recommendations")
def recommendations(limit: int = 6, actor: Actor = Depends(get_actor)):
    return {"data": service.for_student(actor, limit)}


@router.get("/courses/{course_id}/similar")
def similar(course_id: str, limit: int = 5, actor: Actor = Depends(get_actor)):
    return {"data": service.similar(actor, course_id, limit)}


@router.get("/courses/{course_id}/sections")
def enrollable(course_id: str, semester_id: str | None = None,
               actor: Actor = Depends(get_actor)):
    return {"data": service.enrollable(actor, course_id, semester_id)}
