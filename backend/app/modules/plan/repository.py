from __future__ import annotations

from sqlalchemy.engine import Connection

from app.core.errors import AppError
from app.db.procs import exec_sql, query_all, query_one


def my_plan(conn: Connection, student_id: str) -> dict:
    progress = query_one(conn, "SELECT * FROM dbo.vw_MyPlanProgress WHERE 学号=:sid", {"sid": student_id})
    if not progress:
        return {"progress": None, "courses": []}
    courses = query_all(conn, """
        SELECT pc.课程号 AS course_id, c.课程名 AS course_name, c.学分 AS course_credit,
               pc.建议学期 AS term, pc.课程属性 AS attribute, pc.学分 AS credit,
               CASE WHEN EXISTS (
                        SELECT 1 FROM dbo.选课 e
                        JOIN dbo.教学班 s ON s.教学班号=e.教学班号
                        JOIN dbo.成绩 g ON g.选课号=e.选课号
                        WHERE e.学号=:sid AND s.课程号=pc.课程号
                          AND g.状态=N'已发布' AND g.总评 >= 60)
                    THEN N'已修'
                    WHEN EXISTS (
                        SELECT 1 FROM dbo.选课 e
                        JOIN dbo.教学班 s ON s.教学班号=e.教学班号
                        WHERE e.学号=:sid AND s.课程号=pc.课程号 AND e.状态=N'已选')
                    THEN N'在修'
                    ELSE N'未修' END AS status
        FROM dbo.培养方案课程 pc
        JOIN dbo.课程 c ON c.课程号=pc.课程号
        WHERE pc.方案号=:plan
        ORDER BY pc.建议学期, pc.课程号
    """, {"sid": student_id, "plan": progress["方案号"]})
    return {"progress": progress, "courses": courses}


def list_plans(conn: Connection, page: int, size: int) -> tuple[list[dict], int]:
    rows = query_all(conn, """
        SELECT p.方案号 AS plan_id, p.专业号 AS major_id, m.专业名 AS major_name,
               p.入学年级 AS grade, p.版本 AS version, p.总学分 AS total_credits,
               p.状态 AS status, p.生效日期 AS effective_date,
               (SELECT COUNT(1) FROM dbo.培养方案课程 pc WHERE pc.方案号=p.方案号) AS course_count,
               (SELECT ISNULL(SUM(pc.学分),0) FROM dbo.培养方案课程 pc WHERE pc.方案号=p.方案号) AS planned_credits
        FROM dbo.培养方案 p JOIN dbo.专业 m ON m.专业号=p.专业号
        ORDER BY p.专业号, p.入学年级, p.版本 DESC
        OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY
    """, {"off": (max(page, 1) - 1) * size, "lim": size})
    total = query_one(conn, "SELECT COUNT(1) AS n FROM dbo.培养方案")["n"]
    return rows, int(total)


def create_plan(conn: Connection, major_id: str, grade: int, version: int,
                total_credits: float) -> int:
    row = query_one(conn, """
        INSERT dbo.培养方案(专业号,入学年级,版本,总学分,状态)
        OUTPUT INSERTED.方案号
        VALUES (:mid,:grade,:version,:credits,N'草稿')
    """, {"mid": major_id, "grade": grade, "version": version, "credits": total_credits})
    return int(row["方案号"]) if row else 0


def add_course(conn: Connection, plan_id: int, course_id: str, term: int,
               attribute: str, credit: float) -> None:
    if not query_one(conn, "SELECT 1 AS x FROM dbo.培养方案 WHERE 方案号=:p", {"p": plan_id}):
        raise AppError("NOT_FOUND", 404, "培养方案不存在")
    exec_sql(conn, """
        INSERT dbo.培养方案课程(方案号,课程号,建议学期,课程属性,学分)
        VALUES (:p,:c,:t,:a,:cr)
    """, {"p": plan_id, "c": course_id, "t": term, "a": attribute, "cr": credit})


def publish(conn: Connection, plan_id: int) -> None:
    plan = query_one(conn, "SELECT 专业号, 入学年级 FROM dbo.培养方案 WHERE 方案号=:p", {"p": plan_id})
    if not plan:
        raise AppError("NOT_FOUND", 404, "培养方案不存在")
    exec_sql(conn, """
        UPDATE dbo.培养方案 SET 状态=N'停用'
        WHERE 专业号=:mid AND 入学年级=:grade AND 状态=N'生效' AND 方案号<>:p
    """, {"mid": plan["专业号"], "grade": plan["入学年级"], "p": plan_id})
    exec_sql(conn, """
        UPDATE dbo.培养方案 SET 状态=N'生效', 生效日期=CAST(SYSDATETIME() AS DATE)
        WHERE 方案号=:p
    """, {"p": plan_id})
