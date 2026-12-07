from __future__ import annotations

from pydantic import BaseModel, Field


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=40)
    password: str = Field(min_length=1, max_length=200)


class RegisterIn(BaseModel):
    student_id: str = Field(min_length=10, max_length=10)
    name: str = Field(min_length=1, max_length=30)
    username: str = Field(min_length=3, max_length=40)
    password: str = Field(min_length=10, max_length=200)


class ChangePasswordIn(BaseModel):
    old_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=10, max_length=200)


class SwitchRoleIn(BaseModel):
    role: str = Field(min_length=2, max_length=20)


class LoginOut(BaseModel):
    account_id: int
    name: str
    roles: list[str]
    current_role: str
    permissions: list[str]
    csrf: str
    expires_in: int


class MeOut(BaseModel):
    account_id: int
    username: str
    name: str
    roles: list[str]
    current_role: str
    permissions: list[str]
    student_id: str | None = None
    teacher_id: str | None = None
    staff_id: str | None = None


class UserOut(BaseModel):
    account_id: int
    username: str
    person_type: str
    person_name: str | None = None
    status: str
    roles: str | None = None
    last_login: str | None = None


class ApproveUserIn(BaseModel):
    approve: bool = True


class AssignRoleIn(BaseModel):
    role: str
    action: str = Field(default="grant", pattern="^(grant|revoke)$")
    scope_type: str = Field(default="GLOBAL", pattern="^(GLOBAL|SELF|SECTION|COLLEGE)$")
    scope_value: str = "0"
