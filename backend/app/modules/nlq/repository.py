from __future__ import annotations

from sqlalchemy.engine import Connection

from app.db.procs import query_all, query_one
from app.modules.nlq.parser import Vocab


def load_vocab(conn: Connection) -> Vocab:
    colleges = [(r["学院名"], r["学院号"]) for r in
                query_all(conn, "SELECT 学院号, 学院名 FROM dbo.学院 WHERE 是否启用=1")]
    courses = []
    for r in query_all(conn, "SELECT 课程号, 课程名 FROM dbo.课程 WHERE 是否开设=1"):
        base = r["课程名"].split("（")[0]
        courses.append((r["课程名"], r["课程号"], base))
    teachers = [r["姓名"] for r in query_all(conn, "SELECT DISTINCT 姓名 FROM dbo.教师")]
    semesters = [r["学期号"] for r in
                 query_all(conn, "SELECT 学期号 FROM dbo.学期 ORDER BY 学期号 DESC")]
    current = query_one(conn, "SELECT TOP (1) 学期号 FROM dbo.学期 WHERE 是否当前=1")
    return Vocab(colleges=colleges, courses=courses, teachers=teachers,
                 semesters=semesters, current_semester=current["学期号"] if current else None)


def college_ranking(conn: Connection, semester_id: str) -> list[dict]:
    return query_all(conn, """
        SELECT co.学院名 AS 名称,
               COUNT(DISTINCT e.选课号) AS 选课人数,
               CAST(AVG(CASE WHEN g.状态=N'已发布' THEN g.总评 END) AS DECIMAL(5,2)) AS 平均分,
               CAST(100.0 * SUM(CASE WHEN g.状态=N'已发布' AND g.总评>=60 THEN 1 ELSE 0 END)
                    / NULLIF(COUNT(CASE WHEN g.状态=N'已发布' THEN 1 END), 0) AS DECIMAL(5,2)) AS 及格率
        FROM dbo.学院 co
        JOIN dbo.专业 m ON m.学院号=co.学院号
        JOIN dbo.班级 cl ON cl.专业号=m.专业号
        JOIN dbo.学生 st ON st.班号=cl.班号
        JOIN dbo.选课 e ON e.学号=st.学号 AND e.状态=N'已选'
        JOIN dbo.教学班 s ON s.教学班号=e.教学班号 AND s.学期号=:sem
        LEFT JOIN dbo.成绩 g ON g.选课号=e.选课号
        GROUP BY co.学院名
        ORDER BY 平均分 DESC
    """, {"sem": semester_id})
