from __future__ import annotations

import logging

from sqlalchemy import text

from app.core.logging import request_id_var
from app.db.engine import engine

logger = logging.getLogger("coursemgr.audit")


def write_http_audit(*, account_id: int | None, method: str, path: str,
                     status: int, duration_ms: int, ip: str) -> None:
    try:
        module = path.split("/")[1] if path.startswith("/") and len(path.split("/")) > 1 else "http"
        module = (module or "http")[:20]
        with engine.begin() as conn:
            conn.execute(text("""
                INSERT dbo.操作日志(账号号,请求ID,模块,动作,目标表,目标键,时间,IP,结果,耗时毫秒)
                VALUES (:aid,:rid,:module,:action,NULL,:target,SYSDATETIME(),:ip,:result,:ms)
            """), {
                "aid": account_id, "rid": request_id_var.get() or None,
                "module": module, "action": f"{method} {path}"[:30],
                "target": path[:40], "ip": ip,
                "result": "成功" if status < 400 else "失败", "ms": duration_ms,
            })
    except Exception as exc:  # 审计失败不能影响业务
        logger.warning('{"msg":"audit write failed","error":"%s"}', str(exc)[:200])
