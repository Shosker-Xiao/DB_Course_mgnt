from __future__ import annotations

from pydantic import BaseModel, Field


class ApprovalActionIn(BaseModel):
    action: str = Field(pattern="^(approve|reject)$")
    comment: str = Field(default="", max_length=200)
