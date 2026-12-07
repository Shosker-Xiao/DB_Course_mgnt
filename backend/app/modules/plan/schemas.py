from __future__ import annotations

from pydantic import BaseModel, Field


class PlanIn(BaseModel):
    major_id: str = Field(min_length=6, max_length=6)
    grade: int = Field(ge=2000, le=2100)
    version: int = Field(default=1, ge=1)
    total_credits: float = Field(ge=0, le=300)


class PlanCourseIn(BaseModel):
    course_id: str = Field(min_length=8, max_length=8)
    term: int = Field(ge=1, le=8)
    attribute: str = Field(pattern="^(必修|选修)$")
    credit: float = Field(ge=0.5, le=10)
