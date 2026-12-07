from __future__ import annotations

from fastapi import Request

from app.core.config import settings
from app.core.errors import AppError
from app.core.permissions import Actor
from app.core.security import COOKIE_NAME, verify_csrf
from app.db.identity import load_actor
from app.db.uow import uow

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "127.0.0.1"


def user_agent(request: Request) -> str:
    return (request.headers.get("user-agent") or "")[:200]


def optional_actor(request: Request) -> Actor | None:
    if hasattr(request.state, "actor"):
        return request.state.actor
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    with uow(None) as conn:
        actor = load_actor(conn, token)
    request.state.actor = actor
    return actor


def get_actor(request: Request) -> Actor:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise AppError("AUTH_INVALID", 401, "请先登录")
    actor = optional_actor(request)
    if actor is None:
        raise AppError("AUTH_INVALID", 401, "请先登录")
    return actor


async def require_csrf(request: Request) -> None:
    if request.method in SAFE_METHODS:
        return
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise AppError("AUTH_INVALID", 401, "会话无效")
    provided = request.headers.get("x-csrf-token")
    if not provided and request.headers.get("content-type", "").startswith(
        ("application/x-www-form-urlencoded", "multipart/form-data")
    ):
        form = await request.form()
        value = form.get("csrf")
        provided = value if isinstance(value, str) else None
    if not verify_csrf(token, provided):
        raise AppError("AUTH_FORBIDDEN", 403, "CSRF 校验失败，请刷新页面重试")


def session_max_age() -> int:
    return settings.session_ttl_minutes * 60
