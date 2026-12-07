from __future__ import annotations

import logging
import time
from urllib.parse import quote

import anyio
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.docs import get_redoc_html, get_swagger_ui_html
from fastapi.responses import JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.core.config import APP_DIR, settings
from app.core.errors import AppError
from app.core.logging import request_context_middleware, setup_logging
from app.db.audit_writer import write_http_audit
from app.db.engine import engine
from app.modules.academic.router import router as academic_router
from app.modules.approval.router import router as approval_router
from app.modules.audit.router import router as audit_router
from app.modules.auth.router import admin_router
from app.modules.auth.router import router as auth_router
from app.modules.enrollment.router import router as enrollment_router
from app.modules.grade.router import router as grade_router
from app.modules.nlq.router import router as nlq_router
from app.modules.plan.router import router as plan_router
from app.modules.recommend.router import router as recommend_router
from app.modules.search.router import router as search_router
from app.modules.statistics.router import router as statistics_router
from app.modules.ta.router import router as ta_router
from app.modules.transfer.router import router as transfer_router
from app.web import render

logger = logging.getLogger("coursemgr")


def wants_json(request: Request) -> bool:
    if request.url.path.startswith("/api/"):
        return True
    if request.headers.get("hx-request"):
        return True
    accept = request.headers.get("accept", "")
    return "application/json" in accept and "text/html" not in accept


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError):
        request_id = getattr(request.state, "request_id", "")
        if wants_json(request):
            return JSONResponse(exc.to_dict(request_id), status_code=exc.status)
        if exc.status == 401:
            target = request.url.path
            return RedirectResponse(f"/login?next={quote(target)}", status_code=303)
        return render(request, "errors/error.html",
                      {"status": exc.status, "code": exc.code, "message": exc.message},
                      status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError):
        fields = {}
        for err in exc.errors():
            loc = ".".join(str(x) for x in err.get("loc", []) if x != "body")
            fields[loc or "request"] = err.get("msg", "非法值")
        request_id = getattr(request.state, "request_id", "")
        return JSONResponse({
            "error": {"code": "VALIDATION_ERROR", "message": "字段校验失败",
                      "details": {"fields": fields}, "request_id": request_id}
        }, status_code=422)

    @app.exception_handler(Exception)
    async def unhandled_handler(request: Request, exc: Exception):
        request_id = getattr(request.state, "request_id", "")
        logger.exception('{"msg":"unhandled","path":"%s"}', request.url.path)
        if wants_json(request):
            return JSONResponse({
                "error": {"code": "INTERNAL_ERROR", "message": "服务器内部错误",
                          "details": None, "request_id": request_id}
            }, status_code=500)
        return render(request, "errors/error.html",
                      {"status": 500, "code": "INTERNAL_ERROR",
                       "message": "服务器内部错误，请稍后重试"}, status_code=500)


def create_app() -> FastAPI:
    setup_logging()
    app = FastAPI(title="课程管理系统", version="2.0.0",
                  docs_url=None, redoc_url=None, openapi_url="/api/openapi.json")

    @app.middleware("http")
    async def audit_middleware(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        if request.method in {"POST", "PUT", "PATCH", "DELETE"} and not request.url.path.startswith("/static"):
            actor = getattr(request.state, "actor", None)
            elapsed = int((time.perf_counter() - start) * 1000)
            await anyio.to_thread.run_sync(
                lambda: write_http_audit(
                    account_id=actor.account_id if actor else None,
                    method=request.method, path=request.url.path,
                    status=response.status_code, duration_ms=elapsed,
                    ip=(request.client.host if request.client else "127.0.0.1"),
                )
            )
        return response

    app.middleware("http")(request_context_middleware)

    register_exception_handlers(app)

    for router in (auth_router, admin_router, academic_router, plan_router,
                   enrollment_router, grade_router, approval_router, ta_router,
                   statistics_router, recommend_router, search_router, nlq_router,
                   transfer_router, audit_router):
        app.include_router(router, prefix="/api/v1")

    @app.get("/health", tags=["健康检查"])
    def health():
        return {"status": "ok", "name": settings.app_name}

    # 文档页面使用本地 vendored 资源，避免离线/内网环境下 CDN 证书失败导致白屏。
    @app.get("/api/docs", include_in_schema=False)
    def swagger_docs():
        return get_swagger_ui_html(
            openapi_url=app.openapi_url or "/api/openapi.json",
            title=f"{app.title} - Swagger UI",
            swagger_js_url="/static/vendor/swagger/swagger-ui-bundle.js",
            swagger_css_url="/static/vendor/swagger/swagger-ui.css",
            swagger_favicon_url="/static/vendor/swagger/favicon-32x32.png",
        )

    @app.get("/api/redoc", include_in_schema=False)
    def redoc_docs():
        return get_redoc_html(
            openapi_url=app.openapi_url or "/api/openapi.json",
            title=f"{app.title} - ReDoc",
            redoc_js_url="/static/vendor/redoc/redoc.standalone.js",
            redoc_favicon_url="/static/vendor/redoc/favicon-32x32.png",
            with_google_fonts=False,
        )

    @app.get("/health/ready", tags=["健康检查"])
    def ready():
        try:
            with engine.connect() as conn:
                version = conn.execute(text(
                    "SELECT ISNULL(MAX(版本号),0) FROM dbo.SchemaVersion")).scalar()
                semester = conn.execute(text(
                    "SELECT COUNT(1) FROM dbo.学期 WHERE 是否当前=1")).scalar()
            ok = int(version or 0) >= 8 and int(semester or 0) == 1
            return JSONResponse({"status": "ready" if ok else "not_ready",
                                 "schema_version": version,
                                 "current_semester": int(semester or 0)},
                                status_code=200 if ok else 503)
        except Exception as exc:
            logger.warning('{"msg":"readiness failed","error":"%s"}', str(exc)[:200])
            return JSONResponse({"status": "not_ready"}, status_code=503)

    app.mount("/static", StaticFiles(directory=str(APP_DIR / "static")), name="static")

    from app.pages import public_router
    from app.pages import router as pages_router
    app.include_router(public_router)
    app.include_router(pages_router)
    return app


app = create_app()
