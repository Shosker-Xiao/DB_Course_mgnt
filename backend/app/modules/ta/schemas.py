from __future__ import annotations

from pydantic import BaseModel, Field


class TAIn(BaseModel):
    student_id: str = Field(min_length=10, max_length=10)
    duty: str | None = Field(default=None, max_length=100)
