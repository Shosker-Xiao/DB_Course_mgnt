from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.errors import AppError


@dataclass(frozen=True)
class ViewSpec:
    name: str
    columns: tuple[str, ...]
    sortable: Mapping[str, str]
    filters: Mapping[str, str]


def list_view(
    conn: Connection,
    spec: ViewSpec,
    *,
    filters: Mapping[str, object] | None,
    page: int,
    size: int,
    sort: str | None,
    order: str = "asc",
) -> tuple[list[dict], int]:
    where: list[str] = []
    bind: dict[str, object] = {}
    for key, value in (filters or {}).items():
        if value in (None, ""):
            continue
        column = spec.filters.get(key)
        if not column:
            raise AppError("BAD_FILTER", 400, f"不支持的过滤字段：{key}")
        where.append(f"{column} = :{key}")
        bind[key] = value
    clause = (" WHERE " + " AND ".join(where)) if where else ""
    order_column = spec.sortable.get(sort or "", spec.sortable["default"])
    direction = "DESC" if order.lower() == "desc" else "ASC"

    total = conn.execute(
        text(f"SELECT COUNT(1) FROM {spec.name}{clause}"), bind
    ).scalar_one()
    rows = conn.execute(
        text(
            f"SELECT {', '.join(spec.columns)} FROM {spec.name}{clause} "
            f"ORDER BY {order_column} {direction} "
            "OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY"
        ),
        {**bind, "off": (max(page, 1) - 1) * size, "lim": size},
    ).mappings().all()
    return [dict(r) for r in rows], int(total)
