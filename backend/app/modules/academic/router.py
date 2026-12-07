from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.deps import get_actor, require_csrf
from app.core.permissions import Actor
from app.modules.academic.schemas import (
    AssignTeacherIn,
    CollegeIn,
    CourseIn,
    OpenSectionIn,
    SemesterIn,
)
from app.modules.academic.service import AcademicService

router = APIRouter(tags=["教学基础数据"])
service = AcademicService()


def _page(rows: list, total: int, page: int, page_size: int) -> dict:
    pages = (total + page_size - 1) // page_size if page_size else 0
    return {"data": rows, "meta": {"page": page, "page_size": page_size,
                                   "total": total, "pages": pages}}


@router.get("/colleges")
def list_colleges(page: int = 1, page_size: int = 20, actor: Actor = Depends(get_actor)):
    rows, total = service.list_colleges(actor, page, page_size)
    return _page(rows, total, page, page_size)


@router.post("/colleges", status_code=201, dependencies=[Depends(require_csrf)])
def create_college(payload: CollegeIn, actor: Actor = Depends(get_actor)):
    return {"data": service.save_college(actor, payload, None)}


@router.patch("/colleges/{college_id}", dependencies=[Depends(require_csrf)])
def update_college(college_id: str, payload: CollegeIn, actor: Actor = Depends(get_actor)):
    return {"data": service.save_college(actor, payload, college_id)}


@router.get("/majors")
def list_majors(college_id: str | None = None, page: int = 1, page_size: int = 20,
                actor: Actor = Depends(get_actor)):
    rows, total = service.list_majors(actor, college_id, page, page_size)
    return _page(rows, total, page, page_size)


@router.get("/classes")
def list_classes(major_id: str | None = None, page: int = 1, page_size: int = 20,
                 actor: Actor = Depends(get_actor)):
    rows, total = service.list_classes(actor, major_id, page, page_size)
    return _page(rows, total, page, page_size)


@router.get("/teachers")
def list_teachers(college_id: str | None = None, page: int = 1, page_size: int = 20,
                  actor: Actor = Depends(get_actor)):
    rows, total = service.list_teachers(actor, college_id, page, page_size)
    return _page(rows, total, page, page_size)


@router.get("/students")
def list_students(keyword: str | None = None, class_no: str | None = None,
                  page: int = 1, page_size: int = 20, actor: Actor = Depends(get_actor)):
    rows, total = service.list_students(actor, keyword=keyword, class_no=class_no,
                                        page=page, page_size=page_size)
    return _page(rows, total, page, page_size)


@router.get("/courses")
def list_courses(keyword: str | None = None, college_id: str | None = None,
                 nature: str | None = None, page: int = 1, page_size: int = 20,
                 actor: Actor = Depends(get_actor)):
    rows, total = service.list_courses(actor, keyword=keyword, college_id=college_id,
                                       nature=nature, page=page, page_size=page_size)
    return _page(rows, total, page, page_size)


@router.post("/courses", status_code=201, dependencies=[Depends(require_csrf)])
def create_course(payload: CourseIn, actor: Actor = Depends(get_actor)):
    return {"data": service.save_course(actor, payload)}


@router.patch("/courses/{course_id}", dependencies=[Depends(require_csrf)])
def update_course(course_id: str, payload: CourseIn, actor: Actor = Depends(get_actor)):
    return {"data": service.save_course(actor, payload, course_id)}


@router.delete("/courses/{course_id}", dependencies=[Depends(require_csrf)])
def delete_course(course_id: str, actor: Actor = Depends(get_actor)):
    service.delete_course(actor, course_id)
    return {"data": {"ok": True}}


@router.get("/semesters")
def list_semesters(actor: Actor = Depends(get_actor)):
    return {"data": service.list_semesters(actor)}


@router.post("/semesters", status_code=201, dependencies=[Depends(require_csrf)])
def create_semester(payload: SemesterIn, actor: Actor = Depends(get_actor)):
    return {"data": service.create_semester(actor, payload)}


@router.post("/semesters/{semester_id}/current", dependencies=[Depends(require_csrf)])
def set_current_semester(semester_id: str, actor: Actor = Depends(get_actor)):
    service.set_current_semester(actor, semester_id)
    return {"data": {"ok": True}}


@router.get("/sections")
def list_sections(semester_id: str | None = None, course_id: str | None = None,
                  keyword: str | None = None, status: str | None = None,
                  page: int = 1, page_size: int = 20, actor: Actor = Depends(get_actor)):
    rows, total = service.list_sections(actor, semester_id=semester_id, course_id=course_id,
                                        keyword=keyword, status=status, page=page,
                                        page_size=page_size)
    return _page(rows, total, page, page_size)


@router.get("/sections/{section_id}")
def get_section(section_id: int, actor: Actor = Depends(get_actor)):
    return {"data": service.get_section(actor, section_id)}


@router.post("/sections", status_code=201, dependencies=[Depends(require_csrf)])
def open_section(payload: OpenSectionIn, actor: Actor = Depends(get_actor)):
    return {"data": service.open_section(actor, payload)}


@router.post("/sections/{section_id}/teacher", dependencies=[Depends(require_csrf)])
def assign_teacher(section_id: int, payload: AssignTeacherIn, actor: Actor = Depends(get_actor)):
    service.assign_teacher(actor, section_id, payload.teacher_id)
    return {"data": {"ok": True}}
