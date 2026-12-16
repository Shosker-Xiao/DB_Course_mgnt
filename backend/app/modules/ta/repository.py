from __future__ import annotations

from sqlalchemy.engine import Connection

from app.core.errors import AppError
from app.db.procs import call_proc, exec_sql, query_all


def list_tas(conn: Connection, section_id: int) -> list[dict]:
    return query_all(conn, """
        SELECT ta.任命号 AS assignment_id, ta.学号 AS student_id, st.姓名 AS name,
               st.班号 AS class_no, ta.任命人工号 AS appointed_by,
               t.姓名 AS appointed_by_name, ta.任命时间 AS appointed_at,
               ta.状态 AS status, ta.职责 AS duty
        FROM dbo.助教任命 ta
        JOIN dbo.学生 st ON st.学号=ta.学号
        LEFT JOIN dbo.教师 t ON t.工号=ta.任命人工号
        WHERE ta.教学班号=:sid
        ORDER BY ta.状态 DESC, ta.任命时间 DESC
    """, {"sid": section_id})


def assign(conn: Connection, section_id: int, student_id: str, operator: int,
           duty: str | None) -> None:
    call_proc(conn, "sp_AssignTA", {"教学班号": section_id, "学号": student_id,
                                    "操作人": operator, "职责": duty})


def revoke(conn: Connection, section_id: int, student_id: str) -> None:
    n = exec_sql(conn, """
        UPDATE dbo.助教任命 SET 状态=N'已解除'
        WHERE 教学班号=:sid AND 学号=:stid AND 状态=N'有效'
    """, {"sid": section_id, "stid": student_id})
    if n == 0:
        raise AppError("NOT_FOUND", 404, "没有有效的助教任命")
    # 该学生不再担任任何有效助教时，回收 ta 角色；持有旧 ta 会话的请求会因角色失效被拒绝。
    exec_sql(conn, """
        DELETE ar
        FROM dbo.账号角色 ar
        JOIN dbo.角色 r ON r.角色号 = ar.角色号
        JOIN dbo.账号 a ON a.账号号 = ar.账号号
        WHERE a.学号=:stid AND r.角色码='ta'
          AND NOT EXISTS (
              SELECT 1 FROM dbo.助教任命 ta
              WHERE ta.学号=:stid AND ta.状态=N'有效'
          )
    """, {"stid": student_id})


def my_sections(conn: Connection, student_id: str) -> list[dict]:
    return query_all(conn, """
        SELECT s.教学班号 AS section_id, s.课程号 AS course_id, c.课程名 AS course_name,
               c.学分 AS credit, s.学期号 AS semester_id, t.姓名 AS teacher_name,
               s.上课时间 AS time, s.上课地点 AS location, s.容量 AS capacity,
               s.已选人数 AS selected, s.状态 AS status, ta.职责 AS duty
        FROM dbo.助教任命 ta
        JOIN dbo.教学班 s ON s.教学班号=ta.教学班号
        JOIN dbo.课程 c ON c.课程号=s.课程号
        LEFT JOIN dbo.教师 t ON t.工号=s.主讲工号
        WHERE ta.学号=:sid AND ta.状态=N'有效'
        ORDER BY s.学期号 DESC, s.课程号
    """, {"sid": student_id})
