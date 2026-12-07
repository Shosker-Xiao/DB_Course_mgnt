from __future__ import annotations

from fastapi.templating import Jinja2Templates
from starlette.requests import Request

from app.core.config import APP_DIR, settings
from app.core.security import COOKIE_NAME, csrf_for

templates = Jinja2Templates(directory=str(APP_DIR / "templates"))


def _dt(value, fmt: str = "%Y-%m-%d %H:%M") -> str:
    if not value:
        return "-"
    try:
        return value.strftime(fmt)
    except AttributeError:
        return str(value)


ROLE_LABELS = {
    "student": "学生", "ta": "助教", "teacher": "教师", "affairs": "教务",
    "auditor": "审计员", "sysadmin": "系统管理员",
}

templates.env.filters["dt"] = _dt
templates.env.globals["role_label"] = lambda code: ROLE_LABELS.get(code, code)


def base_context(request: Request) -> dict:
    token = request.cookies.get(COOKIE_NAME)
    return {
        "request": request,
        "actor": getattr(request.state, "actor", None),
        "csrf": csrf_for(token) if token else "",
        "app_name": settings.app_name,
        "path": request.url.path,
        "msg": request.query_params.get("msg"),
        "err": request.query_params.get("err"),
    }


def render(request: Request, name: str, context: dict | None = None, status_code: int = 200):
    ctx = base_context(request)
    if context:
        ctx.update(context)
    return templates.TemplateResponse(request, name, ctx, status_code=status_code)
