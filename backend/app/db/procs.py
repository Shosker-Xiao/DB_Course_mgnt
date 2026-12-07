from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.errors import AppError

_CODE_RE = re.compile(r"([A-Z][A-Z0-9_]{2,})\|([^\r\n']+)")


def translate_db_error(exc: Exception) -> AppError:
    raw = str(getattr(exc, "orig", exc))
    match = _CODE_RE.search(raw)
    if match:
        message = re.sub(r"\s*\(\d{5}\).*$", "", match.group(2).strip())
        return AppError.from_code(match.group(1), message)
    if "duplicate key" in raw.lower() or "UNIQUE KEY" in raw:
        return AppError("IMPORT_DUPLICATE", 409, "数据重复")
    return AppError("DB_ERROR", 500, "数据库执行失败")


def _bind(params: Mapping[str, Any] | None) -> tuple[list[str], dict[str, Any]]:
    parts: list[str] = []
    bind: dict[str, Any] = {}
    for idx, (key, value) in enumerate((params or {}).items()):
        name = f"p{idx}"
        parts.append(f"@{key}=:{name}")
        bind[name] = value
    return parts, bind


def call_proc(conn: Connection, name: str, params: Mapping[str, Any] | None = None):
    """调用无 OUTPUT 参数的过程；返回第一个结果集。"""
    parts, bind = _bind(params)
    sql = f"EXEC dbo.{name} " + ", ".join(parts) if parts else f"EXEC dbo.{name}"
    try:
        return conn.execute(text(sql), bind)
    except Exception as exc:
        raise translate_db_error(exc) from exc


def call_proc_out(
    conn: Connection,
    name: str,
    params: Mapping[str, Any] | None,
    out_param: str,
    out_type: str = "BIGINT",
) -> int:
    """调用带单个 OUTPUT 参数的过程，返回输出值。"""
    parts, bind = _bind(params)
    sql = (
        f"DECLARE @result {out_type}; EXEC dbo.{name} "
        + ", ".join(parts + [f"@{out_param}=@result OUTPUT"])
        + "; SELECT @result AS value;"
    )
    try:
        row = conn.execute(text(sql), bind).mappings().first()
        return int(row["value"]) if row and row["value"] is not None else 0
    except Exception as exc:
        raise translate_db_error(exc) from exc


def call_proc_multi_out(
    conn: Connection,
    name: str,
    params: Mapping[str, Any] | None,
    outputs: Mapping[str, str],
):
    """调用带多个 OUTPUT 参数的过程；过程自身的 SELECT 作为第一个结果集返回。"""
    parts, bind = _bind(params)
    decls = ", ".join(f"@{key} {typ}" for key, typ in outputs.items())
    args = parts + [f"@{key}=@{key} OUTPUT" for key in outputs]
    sql = f"DECLARE {decls}; EXEC dbo.{name} " + ", ".join(args) + ";"
    try:
        return conn.execute(text(sql), bind)
    except Exception as exc:
        raise translate_db_error(exc) from exc


def query_all(conn: Connection, sql: str, params: Mapping[str, Any] | None = None) -> list[dict]:
    try:
        return [dict(r) for r in conn.execute(text(sql), params or {}).mappings().all()]
    except Exception as exc:
        raise translate_db_error(exc) from exc


def query_one(conn: Connection, sql: str, params: Mapping[str, Any] | None = None) -> dict | None:
    rows = query_all(conn, sql, params)
    return rows[0] if rows else None


def scalar(conn: Connection, sql: str, params: Mapping[str, Any] | None = None) -> Any:
    try:
        return conn.execute(text(sql), params or {}).scalar()
    except Exception as exc:
        raise translate_db_error(exc) from exc


def exec_sql(conn: Connection, sql: str, params: Mapping[str, Any] | None = None) -> int:
    try:
        result = conn.execute(text(sql), params or {})
        return result.rowcount if result.rowcount is not None else 0
    except Exception as exc:
        raise translate_db_error(exc) from exc


def exec_multi(conn: Connection, sql: str, params: Mapping[str, Any] | None = None) -> list[list[dict]]:
    """执行返回多个结果集的批处理（过程分页 + 总数）。

    SQLAlchemy 2.1 的 CursorResult 不再提供 nextset()，这里直接使用底层
    pyodbc 游标，同时保持同一个连接与事务。命名参数按出现顺序转成 ?。
    """
    params = params or {}
    order: list[str] = []

    def repl(match: re.Match) -> str:
        order.append(match.group(1))
        return "?"

    positional_sql = re.sub(r":([A-Za-z_][A-Za-z0-9_]*)", repl, sql)
    values = tuple(params[key] for key in order)
    raw = conn.connection.cursor()
    try:
        raw.execute(positional_sql, values)
        sets: list[list[dict]] = []
        while True:
            if raw.description:
                columns = [d[0] for d in raw.description]
                sets.append([dict(zip(columns, row, strict=False)) for row in raw.fetchall()])
            else:
                sets.append([])
            if not raw.nextset():
                break
        return sets
    except Exception as exc:
        raise translate_db_error(exc) from exc
    finally:
        try:
            raw.close()
        except Exception:
            pass


def last_id(conn: Connection, table: str) -> int:
    return int(scalar(conn, f"SELECT CAST(IDENT_CURRENT('dbo.{table}') AS INT)") or 0)
