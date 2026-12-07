from __future__ import annotations

from fastapi import APIRouter, Depends

from app.core.deps import get_actor
from app.core.permissions import Actor
from app.modules.search.service import SearchService

router = APIRouter(tags=["检索"])
service = SearchService()


@router.get("/search")
def search(keyword: str | None = None, college_id: str | None = None,
           nature: str | None = None, semester_id: str | None = None,
           sort: str | None = None, page: int = 1, page_size: int = 20,
           actor: Actor = Depends(get_actor)):
    rows, total = service.search(actor, keyword=keyword, college_id=college_id,
                                 nature=nature, semester_id=semester_id, sort=sort,
                                 page=page, page_size=page_size)
    pages = (total + page_size - 1) // page_size if page_size else 0
    return {"data": rows, "meta": {"page": page, "page_size": page_size,
                                   "total": total, "pages": pages}}


@router.get("/search/compare")
def compare(course_ids: str, semester_id: str | None = None,
            actor: Actor = Depends(get_actor)):
    ids = [x.strip() for x in course_ids.split(",") if x.strip()]
    return {"data": service.compare(actor, ids, semester_id)}
