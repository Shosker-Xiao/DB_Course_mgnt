from __future__ import annotations

from pydantic import BaseModel, Field


class ScoreSaveIn(BaseModel):
    usual: float | None = Field(default=None, ge=0, le=100)
    final: float | None = Field(default=None, ge=0, le=100)


class ReviewIn(BaseModel):
    approve: bool
    comment: str = Field(default="", max_length=200)


class CorrectionIn(BaseModel):
    new_total: float = Field(ge=0, le=100)
    reason: str = Field(min_length=2, max_length=200)


class ScoreRow(BaseModel):
    enrollment_id: int
    student_id: str
    name: str
    class_no: str | None = None
    usual: float | None = None
    final: float | None = None
    total: float | None = None
    gpa: float | None = None
    status: str = "未录入"
    version: int = 1
    remark: str | None = None
