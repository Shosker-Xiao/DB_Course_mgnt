from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.core.config import settings
from app.core.errors import AppError
from app.core.permissions import Actor
from app.core.ratelimit import limiter
from app.core.security import (
    hash_password,
    issue_session,
    needs_rehash,
    validate_password_strength,
    verify_password,
)
from app.db.identity import primary_role
from app.db.uow import uow
from app.modules.auth import repository as repo


@dataclass
class LoginResult:
    token: str
    account_id: int
    name: str
    roles: list[str]
    current_role: str
    permissions: list[str]
    csrf: str

    @property
    def expires_in(self) -> int:
        return settings.session_ttl_minutes * 60

    def to_dict(self) -> dict[str, Any]:
        return {
            "account_id": self.account_id,
            "name": self.name,
            "roles": self.roles,
            "current_role": self.current_role,
            "permissions": self.permissions,
            "csrf": self.csrf,
            "expires_in": self.expires_in,
        }


class AuthService:
    def login(self, username: str, password: str, ip: str, ua: str) -> LoginResult:
        limiter.check(f"login:{username}:{ip}", limit=5)
        with uow(None) as conn:
            row = repo.login_account(conn, username, ip, ua)
            if row is None:
                raise AppError("AUTH_BAD_CREDENTIAL", 401, "用户名或密码错误")
            if not verify_password(row["密码哈希"], password):
                repo.login_result(conn, row["账号号"], False, ip, ua, "密码错误")
                raise AppError("AUTH_BAD_CREDENTIAL", 401, "用户名或密码错误")
            repo.login_result(conn, row["账号号"], True, ip, ua, "登录成功")
            if needs_rehash(row["密码哈希"]):
                repo.update_hash(conn, row["账号号"], hash_password(password))
            profile = repo.profile(conn, row["账号号"])
            grants = repo.grants(conn, row["账号号"])
            if not grants:
                raise AppError("AUTH_FORBIDDEN", 403, "账号未授予角色")
            roles = [g["角色码"] for g in grants]
            current = primary_role(roles)
            perms = repo.permissions_for_role(conn, current)
            token = issue_session(row["账号号"], current, int(row["会话版本"]))
            from app.core.security import csrf_for
            return LoginResult(
                token=token,
                account_id=row["账号号"],
                name=profile["姓名"] if profile else username,
                roles=roles,
                current_role=current,
                permissions=perms,
                csrf=csrf_for(token),
            )

    def logout(self, actor: Actor, ip: str, ua: str) -> None:
        with uow(actor) as conn:
            repo.logout(conn, actor.account_id, ip, ua)

    def me(self, actor: Actor) -> dict:
        return {
            "account_id": actor.account_id,
            "username": actor.username,
            "name": actor.name,
            "roles": [g.role_code for g in actor.roles],
            "current_role": actor.current_role,
            "permissions": sorted(actor.permissions),
            "student_id": actor.student_id,
            "teacher_id": actor.teacher_id,
            "staff_id": actor.staff_id,
        }

    def switch_role(self, actor: Actor, role_code: str) -> LoginResult:
        if role_code not in {g.role_code for g in actor.roles}:
            raise AppError("AUTH_FORBIDDEN", 403, "未授予该角色")
        with uow(actor) as conn:
            perms = repo.permissions_for_role(conn, role_code)
            profile = repo.profile(conn, actor.account_id)
        token = issue_session(actor.account_id, role_code, actor.session_version)
        from app.core.security import csrf_for
        return LoginResult(
            token=token,
            account_id=actor.account_id,
            name=profile["姓名"] if profile else actor.name,
            roles=[g.role_code for g in actor.roles],
            current_role=role_code,
            permissions=perms,
            csrf=csrf_for(token),
        )

    def change_password(self, actor: Actor, old: str, new: str) -> None:
        validate_password_strength(new, actor.username)
        with uow(actor) as conn:
            profile = repo.profile(conn, actor.account_id)
            if not profile or not verify_password(profile["密码哈希"], old):
                raise AppError("AUTH_BAD_CREDENTIAL", 401, "原密码错误")
            if verify_password(profile["密码哈希"], new):
                raise AppError("VALIDATION_ERROR", 422, "新密码不能与原密码相同")
            repo.change_password(conn, actor.account_id, hash_password(new))

    def register_student(self, student_id: str, name: str, username: str, password: str) -> int:
        validate_password_strength(password, username)
        with uow() as conn:
            return repo.register_student(conn, student_id.strip(), name.strip(), username.strip(),
                                         hash_password(password))

    # ---------- 管理端 ----------
    def list_users(self, actor: Actor, *, keyword: str | None, status: str | None,
                   person_type: str | None, page: int, page_size: int):
        actor.require("user.manage")
        with uow(actor) as conn:
            rows, total = repo.list_users(conn, keyword=keyword, status=status,
                                          person_type=person_type, page=page, size=page_size)
        return rows, total

    def approve_user(self, actor: Actor, account_id: int, approve: bool) -> None:
        actor.require("user.manage")
        with uow(actor) as conn:
            repo.set_user_status(conn, account_id, "正常" if approve else "停用")

    def assign_role(self, actor: Actor, account_id: int, role: str, action: str,
                    scope_type: str, scope_value: str) -> None:
        actor.require("user.manage")
        with uow(actor) as conn:
            repo.assign_role(conn, account_id, role, action, scope_type, scope_value)

    def list_roles(self, actor: Actor) -> list[dict]:
        actor.require("user.manage")
        with uow(actor) as conn:
            return repo.list_roles(conn)
