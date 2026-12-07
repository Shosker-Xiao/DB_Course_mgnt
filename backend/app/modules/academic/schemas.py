from __future__ import annotations

from pydantic import BaseModel, Field


class CollegeIn(BaseModel):
    college_id: str = Field(min_length=4, max_length=4)
    name: str = Field(min_length=2, max_length=40)
    dean_id: str | None = None
    phone: str | None = None


class CourseIn(BaseModel):
    course_id: str = Field(min_length=8, max_length=8)
    name: str = Field(min_length=2, max_length=60)
    credit: float = Field(ge=0.5, le=10)
    hours: int = Field(ge=8, le=200)
    nature: str = Field(pattern="^(必修|选修|通识)$")
    college_id: str = Field(min_length=4, max_length=4)


class SemesterIn(BaseModel):
    semester_id: str = Field(min_length=11, max_length=11)
    year: str = Field(min_length=9, max_length=9)
    term: int = Field(ge=1, le=3)
    enroll_start: str
    enroll_end: str
    teach_start: str
    teach_end: str


class OpenSectionIn(BaseModel):
    course_id: str = Field(min_length=8, max_length=8)
    semester_id: str = Field(min_length=11, max_length=11)
    time: str = Field(min_length=3, max_length=60)
    location: str = Field(min_length=1, max_length=40)
    capacity: int = Field(ge=1, le=300)
    teacher_id: str | None = None


class AssignTeacherIn(BaseModel):
    teacher_id: str = Field(min_length=8, max_length=8)


class SectionOut(BaseModel):
    section_id: int
    course_id: str
    course_name: str
    credit: float
    nature: str
    college: str
    semester_id: str
    teacher_id: str | None = None
    teacher_name: str | None = None
    class_no: int
    time: str
    location: str
    capacity: int
    selected: int
    seats: int
    status: str
    enrolled: bool = False
    conflict: bool = False
