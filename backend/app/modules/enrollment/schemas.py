from __future__ import annotations

from pydantic import BaseModel, Field


class EnrollIn(BaseModel):
    section_id: int


class SpecialEnrollIn(BaseModel):
    section_id: int
    reason: str = Field(min_length=2, max_length=200)
    idempotency_key: str | None = Field(default=None, max_length=56)


class ScheduleItem(BaseModel):
    enrollment_id: int
    section_id: int
    course_id: str
    course_name: str
    credit: float
    teacher_name: str | None = None
    time: str
    location: str
    semester_id: str


class RosterItem(BaseModel):
    enrollment_id: int | None = None
    student_id: str
    name: str
    class_no: str | None = None
    phone: str | None = None
    email: str | None = None
    status: str | None = None
