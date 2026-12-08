from __future__ import annotations

from fastapi import APIRouter, Depends, File, UploadFile
from fastapi.responses import Response

from app.core.deps import get_actor, require_csrf
from app.core.permissions import Actor
from app.modules.transfer.service import TransferService

router = APIRouter(tags=["导入导出"])
service = TransferService()


@router.post("/imports/students", dependencies=[Depends(require_csrf)])
async def import_students(file: UploadFile = File(...), actor: Actor = Depends(get_actor)):
    data = await file.read()
    return {"data": service.import_students(actor, file.filename, data)}


@router.post("/imports/courses", dependencies=[Depends(require_csrf)])
async def import_courses(file: UploadFile = File(...), actor: Actor = Depends(get_actor)):
    data = await file.read()
    return {"data": service.import_courses(actor, file.filename, data)}


@router.get("/exports/courses")
def export_courses(actor: Actor = Depends(get_actor)):
    data = service.export_courses(actor)
    return Response(content=data, media_type="application/xml",
                    headers={"Content-Disposition": 'attachment; filename="courses.xml"'})


@router.get("/exports/students")
def export_students(actor: Actor = Depends(get_actor)):
    data, filename = service.export_students(actor)
    return Response(content=data, media_type=(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/exports/grades")
def export_grades(section_id: int, fmt: str = "docx", actor: Actor = Depends(get_actor)):
    data, filename, media_type = service.export_grades(actor, section_id, fmt)
    return Response(content=data, media_type=media_type,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@router.get("/exports/students/template")
def template(actor: Actor = Depends(get_actor)):
    return Response(content=service.template(), media_type=(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
        headers={"Content-Disposition": 'attachment; filename="students_template.xlsx"'})
