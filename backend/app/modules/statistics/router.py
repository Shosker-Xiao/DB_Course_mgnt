from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import Response
from pydantic import BaseModel

from app.core.deps import get_actor, require_csrf
from app.core.permissions import Actor
from app.modules.statistics.service import StatisticsService

router = APIRouter(tags=["统计"])
service = StatisticsService()


class ExportIn(BaseModel):
    kind: str
    semester_id: str | None = None
    college_id: str | None = None


@router.get("/stats/courses")
def course_stats(semester_id: str | None = None, college_id: str | None = None,
                 actor: Actor = Depends(get_actor)):
    return {"data": service.course_stats(actor, semester_id, college_id)}


@router.get("/stats/teachers")
def teacher_workload(semester_id: str | None = None, actor: Actor = Depends(get_actor)):
    return {"data": service.teacher_workload(actor, semester_id)}


@router.get("/stats/colleges/{college_id}")
def college_drill(college_id: str, semester_id: str | None = None,
                  actor: Actor = Depends(get_actor)):
    return {"data": service.drill_college(actor, college_id, semester_id)}


@router.get("/stats/sections/{section_id}/distribution")
def section_distribution(section_id: int, semester_id: str | None = None,
                         actor: Actor = Depends(get_actor)):
    return {"data": service.section_distribution(actor, section_id, semester_id)}


@router.get("/stats/overview")
def overview(semester_id: str | None = None, actor: Actor = Depends(get_actor)):
    return {"data": service.overview(actor, semester_id)}


@router.post("/stats/exports", dependencies=[Depends(require_csrf)])
def export(payload: ExportIn, actor: Actor = Depends(get_actor)):
    data, filename, media_type = service.export(actor, payload.kind, payload.semester_id,
                                                payload.college_id)
    return Response(content=data, media_type=media_type,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
