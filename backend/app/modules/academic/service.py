from __future__ import annotations

from app.core.errors import AppError
from app.core.permissions import Actor
from app.db.uow import uow
from app.modules.academic import repository as repo
from app.modules.academic.schemas import CourseIn, OpenSectionIn, SemesterIn


class AcademicService:
    def list_colleges(self, actor: Actor, page: int, page_size: int):
        with uow(actor) as conn:
            rows, total = repo.list_colleges(conn, page, page_size)
        return rows, total

    def save_college(self, actor: Actor, data, college_id: str | None = None):
        actor.require("course.manage")
        with uow(actor) as conn:
            repo.save_college(conn, data.model_dump(), college_id)
        return {"ok": True}

    def list_majors(self, actor: Actor, college_id: str | None, page: int, page_size: int):
        with uow(actor) as conn:
            rows, total = repo.list_majors(conn, college_id, page, page_size)
        return rows, total

    def list_classes(self, actor: Actor, major_id: str | None, page: int, page_size: int):
        with uow(actor) as conn:
            rows, total = repo.list_classes(conn, major_id, page, page_size)
        return rows, total

    def list_teachers(self, actor: Actor, college_id: str | None, page: int, page_size: int):
        with uow(actor) as conn:
            rows, total = repo.list_teachers(conn, college_id, page, page_size)
        return rows, total

    def all_teachers(self, actor: Actor, college_id: str | None = None):
        with uow(actor) as conn:
            return repo.all_teachers(conn, college_id)

    def all_courses(self, actor: Actor):
        with uow(actor) as conn:
            return repo.all_courses(conn)

    def list_students(self, actor: Actor, *, keyword: str | None, class_no: str | None,
                      page: int, page_size: int):
        actor.require("course.manage", "data.import", "user.manage")
        with uow(actor) as conn:
            rows, total = repo.list_students(conn, keyword=keyword, class_no=class_no,
                                             page=page, size=page_size)
        return rows, total

    def list_courses(self, actor: Actor, *, keyword: str | None, college_id: str | None,
                     nature: str | None, page: int, page_size: int):
        actor.require("course.view")
        with uow(actor) as conn:
            rows, total = repo.list_courses(conn, keyword=keyword, college_id=college_id,
                                            nature=nature, page=page, size=page_size)
        return rows, total

    def save_course(self, actor: Actor, payload: CourseIn, course_id: str | None = None):
        actor.require("course.manage")
        data = payload.model_dump()
        with uow(actor) as conn:
            if course_id and not repo.course_detail(conn, course_id):
                raise AppError("NOT_FOUND", 404, "课程不存在")
            repo.save_course(conn, data, course_id)
            return repo.course_detail(conn, course_id or payload.course_id)

    def delete_course(self, actor: Actor, course_id: str) -> None:
        actor.require("course.manage")
        with uow(actor) as conn:
            repo.delete_course(conn, course_id)

    def list_semesters(self, actor: Actor):
        with uow(actor) as conn:
            return repo.list_semesters(conn)

    def create_semester(self, actor: Actor, payload: SemesterIn):
        actor.require("course.manage")
        with uow(actor) as conn:
            repo.create_semester(conn, payload.model_dump())
        return {"semester_id": payload.semester_id}

    def set_current_semester(self, actor: Actor, semester_id: str) -> None:
        actor.require("course.manage")
        with uow(actor) as conn:
            repo.set_current_semester(conn, semester_id)

    def list_sections(self, actor: Actor, *, semester_id: str | None, course_id: str | None,
                      keyword: str | None, status: str | None, page: int, page_size: int,
                      nature: str | None = None):
        with uow(actor) as conn:
            if not semester_id and actor.current_role in ("student", "ta"):
                current = repo.current_semester(conn)
                semester_id = current["学期号"] if current else None
            rows, total = repo.list_sections(
                conn, actor_role=actor.current_role, student_id=actor.student_id,
                teacher_id=actor.teacher_id, semester_id=semester_id, course_id=course_id,
                keyword=keyword, nature=nature, status=status, page=page, size=page_size,
            )
        return rows, total

    def get_section(self, actor: Actor, section_id: int):
        with uow(actor) as conn:
            row = repo.section_detail(conn, section_id, actor.student_id)
            if not row:
                raise AppError("NOT_FOUND", 404, "教学班不存在")
            if actor.current_role == "teacher" and row["主讲工号"] != actor.teacher_id:
                raise AppError("AUTH_FORBIDDEN", 403, "只能查看本人教学班")
            return row

    def open_section(self, actor: Actor, payload: OpenSectionIn):
        actor.require("section.open")
        teacher_id = actor.teacher_id or payload.teacher_id
        if not teacher_id:
            raise AppError("VALIDATION_ERROR", 422, "缺少教师工号")
        if actor.current_role == "teacher" and payload.teacher_id and payload.teacher_id != actor.teacher_id:
            raise AppError("AUTH_FORBIDDEN", 403, "只能为本人申请开课")
        with uow(actor) as conn:
            row = repo.open_section(conn, teacher_id, payload.course_id, payload.semester_id,
                                    payload.time, payload.location, payload.capacity,
                                    actor.account_id)
        return {"section_id": row.get("教学班号"), "approval_id": row.get("审批号"),
                "status": "待审批"}

    def assign_teacher(self, actor: Actor, section_id: int, teacher_id: str) -> None:
        actor.require("section.assign_teacher")
        with uow(actor) as conn:
            repo.assign_teacher(conn, section_id, teacher_id, actor.account_id)
