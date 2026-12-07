from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.core.logging import request_id_var
from app.core.permissions import Actor
from app.db.engine import engine


def set_session_context(conn: Connection, actor: Actor | None) -> None:
    values = {
        "account_id": actor.account_id if actor else None,
        "role": actor.current_role if actor else "anonymous",
        "student_id": actor.student_id if actor else None,
        "teacher_id": actor.teacher_id if actor else None,
        "request_id": request_id_var.get() or None,
    }
    for key, value in values.items():
        conn.execute(
            text("EXEC sys.sp_set_session_context @key=:k, @value=:v"),
            {"k": key, "v": value},
        )


@contextmanager
def uow(actor: Actor | None = None) -> Iterator[Connection]:
    conn = engine.connect()
    trans = conn.begin()
    try:
        set_session_context(conn, actor)
        yield conn
        trans.commit()
    except Exception:
        trans.rollback()
        raise
    finally:
        conn.close()
