from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy.engine import Connection

from app.db.procs import exec_multi, query_all


def search(conn: Connection, *, account_id: int | None, module: str | None,
           action: str | None, start: datetime | None, end: datetime | None,
           result: str | None, page: int, size: int) -> tuple[list[dict], int]:
    sets = exec_multi(conn, """
        EXEC dbo.sp_AuditQuery @账号号=:aid, @模块=:module, @动作=:action,
             @开始=:start, @结束=:end, @结果=:result, @页=:page, @页大小=:size
    """, {"aid": account_id, "module": module, "action": action, "start": start,
          "end": end, "result": result, "page": page, "size": size})
    rows = sets[0] if sets else []
    total = int(sets[1][0]["总数"]) if len(sets) > 1 and sets[1] else 0
    return rows, total


def login_logs(conn: Connection, *, username: str | None, result: str | None,
               start: datetime | None, end: datetime | None,
               page: int, size: int) -> tuple[list[dict], int]:
    where, bind = [], {}
    if username:
        where.append("用户名 LIKE :username")
        bind["username"] = f"%{username}%"
    if result:
        where.append("结果 = :result")
        bind["result"] = result
    if start:
        where.append("时间 >= :start")
        bind["start"] = start
    if end:
        where.append("时间 <= :end")
        bind["end"] = end
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    total = int(query_all(conn, f"SELECT COUNT(1) AS n FROM dbo.登录日志{clause}", bind)[0]["n"])
    rows = query_all(conn, f"""
        SELECT l.日志号, l.用户名, l.时间, l.IP, l.UA, l.结果, l.原因, l.账号号
        FROM dbo.登录日志 l{clause}
        ORDER BY l.时间 DESC, l.日志号 DESC
        OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY
    """, {**bind, "off": (page - 1) * size, "lim": size})
    return rows, total


def stats(conn: Connection, days: int = 7) -> dict:
    since = datetime.now() - timedelta(days=days)
    login_daily = query_all(conn, """
        SELECT CAST(时间 AS DATE) AS 日期, 结果, COUNT(1) AS 次数
        FROM dbo.登录日志 WHERE 时间 >= :since
        GROUP BY CAST(时间 AS DATE), 结果 ORDER BY 日期
    """, {"since": since})
    failures = query_all(conn, """
        SELECT TOP (10) 用户名, COUNT(1) AS 次数, MAX(时间) AS 最近时间
        FROM dbo.登录日志 WHERE 结果=N'失败' AND 时间 >= :since
        GROUP BY 用户名 ORDER BY 次数 DESC
    """, {"since": since})
    modules = query_all(conn, """
        SELECT 模块, COUNT(1) AS 次数
        FROM dbo.操作日志 WHERE 时间 >= :since
        GROUP BY 模块 ORDER BY 次数 DESC
    """, {"since": since})
    writes = query_all(conn, """
        SELECT TOP (10) 动作, COUNT(1) AS 次数
        FROM dbo.操作日志 WHERE 时间 >= :since AND 结果=N'成功'
        GROUP BY 动作 ORDER BY 次数 DESC
    """, {"since": since})
    return {"login_daily": login_daily, "failures": failures,
            "modules": modules, "actions": writes, "days": days}
