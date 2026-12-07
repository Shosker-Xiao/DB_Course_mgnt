from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Generic, TypeVar

from fastapi import Query

T = TypeVar("T")


@dataclass
class PageIn:
    page: int = 1
    page_size: int = 20
    sort: str | None = None
    order: str = "asc"

    @property
    def offset(self) -> int:
        return (max(self.page, 1) - 1) * self.size

    @property
    def size(self) -> int:
        return min(max(self.page_size, 1), 100)


def page_params(
    page: int = Query(1, ge=1, description="页码，从 1 开始"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数，最大 100"),
    sort: str | None = Query(None, description="排序字段（白名单）"),
    order: str = Query("asc", pattern="^(asc|desc)$"),
) -> PageIn:
    return PageIn(page=page, page_size=page_size, sort=sort, order=order)


@dataclass
class Page(Generic[T]):
    data: list[T]
    total: int
    page: int
    page_size: int

    def meta(self) -> dict[str, Any]:
        return {
            "page": self.page,
            "page_size": self.page_size,
            "total": self.total,
            "pages": (self.total + self.page_size - 1) // self.page_size if self.page_size else 0,
        }


def paginate(rows: list[T], total: int, page: int, page_size: int) -> Page[T]:
    return Page(data=rows, total=total, page=page, page_size=page_size)
