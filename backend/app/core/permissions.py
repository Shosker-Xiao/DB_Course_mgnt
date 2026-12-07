from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from enum import StrEnum
from functools import wraps
from typing import Any

from app.core.errors import AppError


class Perm(StrEnum):
    COURSE_VIEW = "course.view"
    COURSE_MANAGE = "course.manage"
    SECTION_OPEN = "section.open"
    SECTION_APPROVE = "section.approve"
    SECTION_ASSIGN = "section.assign_teacher"
    ENROLL_SELECT = "enroll.select"
    ENROLL_DROP = "enroll.drop"
    ENROLL_VIEW_SECTION = "enroll.view_section"
    SCORE_ENTRY = "score.entry"
    SCORE_REVIEW = "score.review"
    SCORE_PUBLISH = "score.publish"
    SCORE_VIEW_SELF = "score.view_self"
    TA_ASSIGN = "ta.assign"
    PLAN_VIEW = "plan.view"
    PLAN_MANAGE = "plan.manage"
    STATS_VIEW = "stats.view"
    AUDIT_VIEW = "audit.view"
    USER_MANAGE = "user.manage"
    ROLE_ASSIGN = "role.assign"
    SYSTEM_PARAM = "system.param"
    DATA_IMPORT = "data.import"
    DATA_EXPORT = "data.export"


class Scope(StrEnum):
    SELF = "SELF"
    SECTION = "SECTION"
    COLLEGE = "COLLEGE"
    GLOBAL = "GLOBAL"


@dataclass
class RoleGrant:
    role_code: str
    role_name: str
    scope_type: str
    scope_value: str


@dataclass
class Actor:
    account_id: int
    username: str
    name: str
    roles: list[RoleGrant]
    current_role: str
    permissions: set[str] = field(default_factory=set)
    student_id: str | None = None
    teacher_id: str | None = None
    staff_id: str | None = None
    college_id: str | None = None
    session_version: int = 1

    def has(self, perm: Perm | str) -> bool:
        return str(perm) in self.permissions

    def require(self, *perms: Perm | str) -> None:
        if not any(self.has(p) for p in perms):
            raise AppError("AUTH_FORBIDDEN", 403, "无此操作权限")

    def role_in(self, *codes: str) -> bool:
        return self.current_role in codes

    @property
    def is_student(self) -> bool:
        return self.current_role == "student"

    @property
    def is_teacher(self) -> bool:
        return self.current_role == "teacher"

    @property
    def is_ta(self) -> bool:
        return self.current_role == "ta"

    @property
    def is_affairs(self) -> bool:
        return self.current_role == "affairs"

    @property
    def is_auditor(self) -> bool:
        return self.current_role == "auditor"

    @property
    def is_admin(self) -> bool:
        return self.current_role == "sysadmin"

    @property
    def is_global(self) -> bool:
        return self.current_role in ("affairs", "auditor", "sysadmin")

    def scope(self, role_code: str | None = None) -> str:
        code = role_code or self.current_role
        for grant in self.roles:
            if grant.role_code == code:
                return grant.scope_type
        return Scope.SELF


def require(perm: Perm, scope: Scope | None = None) -> Callable:
    """服务层权限装饰器：actor 必须是第一个参数。"""

    def decorator(fn: Callable) -> Callable:
        @wraps(fn)
        def wrapper(self, actor: Actor, *args: Any, **kwargs: Any):
            actor.require(perm)
            if scope is not None and not _scope_allows(actor, perm, scope):
                raise AppError("AUTH_FORBIDDEN", 403, "超出数据范围")
            return fn(self, actor, *args, **kwargs)

        return wrapper

    return decorator


def _scope_allows(actor: Actor, perm: Perm, required: Scope) -> bool:
    order = {Scope.SELF: 0, Scope.SECTION: 1, Scope.COLLEGE: 2, Scope.GLOBAL: 3}
    granted = Scope(actor.scope()) if actor.scope() in Scope._value2member_map_ else Scope.SELF
    return order[granted] >= order[required]


def ensure_section_scope(conn, actor: Actor, section_id: int) -> None:
    """教学班数据域：教务/管理员/审计全局；教师本人主讲；助教有效任命。"""
    if actor.current_role in ("affairs", "sysadmin", "auditor"):
        return
    if actor.current_role == "teacher" and actor.teacher_id:
        row = conn.execute(
            __import__("sqlalchemy").text(
                "SELECT 1 FROM dbo.教学班 WHERE 教学班号=:s AND 主讲工号=:t"
            ),
            {"s": section_id, "t": actor.teacher_id},
        ).first()
        if row:
            return
    if actor.student_id:
        row = conn.execute(
            __import__("sqlalchemy").text(
                "SELECT 1 FROM dbo.助教任命 WHERE 教学班号=:s AND 学号=:sid AND 状态=N'有效'"
            ),
            {"s": section_id, "sid": actor.student_id},
        ).first()
        if row:
            return
    raise AppError("AUTH_FORBIDDEN", 403, "超出教学班数据范围")


def ensure_self_student(actor: Actor, student_id: str | None) -> None:
    if actor.is_global:
        return
    if not student_id or actor.student_id != student_id:
        raise AppError("AUTH_FORBIDDEN", 403, "只能查看本人数据")


def as_permission_list(perms: Iterable[str]) -> list[str]:
    return sorted(set(perms))
