from __future__ import annotations

import logging
import sys
import time
import uuid
from contextvars import ContextVar
from logging.handlers import TimedRotatingFileHandler

from starlette.requests import Request

from app.core.config import BASE_DIR

request_id_var: ContextVar[str] = ContextVar("request_id", default="")
account_id_var: ContextVar[int | None] = ContextVar("account_id", default=None)
role_var: ContextVar[str] = ContextVar("role", default="anonymous")

logger = logging.getLogger("coursemgr")


def setup_logging() -> None:
    if logger.handlers:
        return
    logger.setLevel(logging.INFO)
    fmt = logging.Formatter(
        '{"ts":"%(asctime)s","level":"%(levelname)s","request_id":"%(request_id)s",'
        '"account_id":"%(account_id)s","role":"%(role)s","msg":%(message)s}'
    )

    class ContextFilter(logging.Filter):
        def filter(self, record: logging.LogRecord) -> bool:
            record.request_id = request_id_var.get()
            record.account_id = account_id_var.get()
            record.role = role_var.get()
            return True

    stream = logging.StreamHandler(sys.stdout)
    stream.setFormatter(fmt)
    stream.addFilter(ContextFilter())
    logger.addHandler(stream)

    log_dir = BASE_DIR / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    file_handler = TimedRotatingFileHandler(log_dir / "app.log", when="midnight",
                                            backupCount=14, encoding="utf-8")
    file_handler.setFormatter(fmt)
    file_handler.addFilter(ContextFilter())
    logger.addHandler(file_handler)


async def request_context_middleware(request: Request, call_next):
    rid = uuid.uuid4().hex
    token = request_id_var.set(rid)
    start = time.perf_counter()
    request.state.request_id = rid
    try:
        response = await call_next(request)
    finally:
        elapsed = int((time.perf_counter() - start) * 1000)
        request_id_var.reset(token)
        if request.url.path.startswith("/static"):
            pass
        else:
            logger.info(
                '{"method":"%s","path":"%s","duration_ms":%d}',
                request.method, request.url.path, elapsed,
            )
    response.headers["X-Request-ID"] = rid
    return response
