from __future__ import annotations

from sqlalchemy.engine import Connection

from app.db.procs import exec_multi, query_all, query_one


def course_stats(conn: Connection, semester_id: str, college_id: str | None) -> tuple[list[dict], list[dict]]:
    sql = "EXEC dbo.sp_StatsCourse @学期号=:sem, @学院号=:cid"
    sets = exec_multi(conn, sql, {"sem": semester_id, "cid": college_id})
    rows = sets[0] if sets else []
    distribution = sets[1] if len(sets) > 1 else []
    return rows, distribution


def college_drill(conn: Connection, semester_id: str, college_id: str | None) -> list[dict]:
    sets = exec_multi(conn, "EXEC dbo.sp_StatsCollege @学院号=:cid, @学期号=:sem",
                      {"cid": college_id, "sem": semester_id})
    return sets[0] if sets else []


def teacher_workload(conn: Connection, semester_id: str) -> list[dict]:
    return query_all(conn, """
        SELECT t.工号 AS teacher_id, t.姓名 AS teacher_name, c.学院名 AS college,
               COUNT(DISTINCT s.教学班号) AS section_count,
               COUNT(DISTINCT e.选课号) AS student_count
        FROM dbo.教师 t
        JOIN dbo.学院 c ON c.学院号=t.学院号
        JOIN dbo.教学班 s ON s.主讲工号=t.工号 AND s.学期号=:sem
        LEFT JOIN dbo.选课 e ON e.教学班号=s.教学班号 AND e.状态=N'已选'
        GROUP BY t.工号, t.姓名, c.学院名
        ORDER BY COUNT(DISTINCT e.选课号) DESC, t.工号
    """, {"sem": semester_id})


def course_options(conn: Connection, semester_id: str) -> list[dict]:
    return query_all(conn, """
        SELECT DISTINCT c.课程号, c.课程名
        FROM dbo.教学班 s JOIN dbo.课程 c ON c.课程号=s.课程号
        WHERE s.学期号=:sem ORDER BY c.课程号
    """, {"sem": semester_id})


def overview(conn: Connection, semester_id: str) -> dict:
    return query_one(conn, """
        SELECT (SELECT COUNT(1) FROM dbo.学生 WHERE 学籍状态=N'在读') AS students,
               (SELECT COUNT(1) FROM dbo.教学班 WHERE 学期号=:sem) AS sections,
               (SELECT COUNT(1) FROM dbo.选课 e JOIN dbo.教学班 s ON s.教学班号=e.教学班号
                WHERE s.学期号=:sem AND e.状态=N'已选') AS enrollments,
               (SELECT COUNT(1) FROM dbo.审批单 WHERE 状态=N'待审批') AS pending_approvals
    """, {"sem": semester_id})
