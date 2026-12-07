from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response

from app.core.config import settings
from app.core.deps import client_ip, get_actor, require_csrf, user_agent
from app.core.permissions import Actor
from app.core.security import COOKIE_NAME, CSRF_COOKIE
from app.modules.auth.schemas import (
    ApproveUserIn,
    AssignRoleIn,
    ChangePasswordIn,
    LoginIn,
    RegisterIn,
    SwitchRoleIn,
)
from app.modules.auth.service import AuthService

service = AuthService()
router = APIRouter(prefix="/auth", tags=["认证"])
admin_router = APIRouter(prefix="/admin", tags=["管理"])


def set_auth_cookies(response: Response, token: str, csrf: str) -> None:
    max_age = settings.session_ttl_minutes * 60
    response.set_cookie(COOKIE_NAME, token, max_age=max_age, httponly=True,
                        samesite="lax", secure=settings.cookie_secure, path="/")
    response.set_cookie(CSRF_COOKIE, csrf, max_age=max_age, httponly=False,
                        samesite="lax", secure=settings.cookie_secure, path="/")


def clear_auth_cookies(response: Response) -> None:
    response.delete_cookie(COOKIE_NAME, path="/")
    response.delete_cookie(CSRF_COOKIE, path="/")


@router.post("/login", response_model=dict)
def login(payload: LoginIn, request: Request, response: Response):
    result = service.login(payload.username, payload.password,
                           client_ip(request), user_agent(request))
    set_auth_cookies(response, result.token, result.csrf)
    return {"data": result.to_dict()}


@router.post("/logout", dependencies=[Depends(require_csrf)])
def logout(response: Response, request: Request, actor: Actor = Depends(get_actor)):
    service.logout(actor, client_ip(request), user_agent(request))
    clear_auth_cookies(response)
    return {"data": {"ok": True}}


@router.get("/me", response_model=dict)
def me(actor: Actor = Depends(get_actor)):
    return {"data": service.me(actor)}


@router.post("/switch-role", dependencies=[Depends(require_csrf)])
def switch_role(payload: SwitchRoleIn, response: Response,
                actor: Actor = Depends(get_actor)):
    result = service.switch_role(actor, payload.role)
    set_auth_cookies(response, result.token, result.csrf)
    return {"data": result.to_dict()}


@router.post("/change-password", dependencies=[Depends(require_csrf)])
def change_password(payload: ChangePasswordIn, response: Response,
                    actor: Actor = Depends(get_actor)):
    service.change_password(actor, payload.old_password, payload.new_password)
    clear_auth_cookies(response)
    return {"data": {"ok": True, "message": "密码已修改，请重新登录"}}


@router.post("/register", status_code=201)
def register(payload: RegisterIn):
    account_id = service.register_student(payload.student_id, payload.name,
                                          payload.username, payload.password)
    return {"data": {"account_id": account_id, "status": "待审核"}}


@admin_router.get("/users")
def list_users(keyword: str | None = None, status: str | None = None,
               person_type: str | None = None, page: int = 1, page_size: int = 20,
               actor: Actor = Depends(get_actor)):
    rows, total = service.list_users(actor, keyword=keyword, status=status,
                                     person_type=person_type, page=page, page_size=page_size)
    pages = (total + page_size - 1) // page_size if page_size else 0
    return {"data": rows, "meta": {"page": page, "page_size": page_size,
                                   "total": total, "pages": pages}}


@admin_router.post("/users/{account_id}/approve", dependencies=[Depends(require_csrf)])
def approve_user(account_id: int, payload: ApproveUserIn | None = None,
                 actor: Actor = Depends(get_actor)):
    service.approve_user(actor, account_id, True if payload is None else payload.approve)
    return {"data": {"account_id": account_id, "ok": True}}


@admin_router.post("/users/{account_id}/roles", dependencies=[Depends(require_csrf)])
def assign_role(account_id: int, payload: AssignRoleIn, actor: Actor = Depends(get_actor)):
    service.assign_role(actor, account_id, payload.role, payload.action,
                        payload.scope_type, payload.scope_value)
    return {"data": {"account_id": account_id, "ok": True}}


@admin_router.get("/roles")
def list_roles(actor: Actor = Depends(get_actor)):
    return {"data": service.list_roles(actor)}
