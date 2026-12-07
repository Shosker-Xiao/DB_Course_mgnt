from __future__ import annotations

from sqlalchemy.engine import Connection

from app.db.procs import call_proc, query_all


def for_student(conn: Connection, student_id: str, limit: int) -> list[dict]:
    result = call_proc(conn, "sp_RecommendCourses", {"学号": student_id, "数量": limit})
    return [dict(r) for r in result.mappings().all()]


def similar(conn: Connection, course_id: str, limit: int) -> list[dict]:
    return query_all(conn, """
        SELECT TOP (:lim) c.课程号 AS course_id, c.课程名 AS course_name, c.学分 AS credit,
               c.课程性质 AS nature, co.学院名 AS college,
               CAST(100.0 * (
                   CASE WHEN c.开课学院号 = base.开课学院号 THEN 40 ELSE 0 END +
                   CASE WHEN c.课程性质 = base.课程性质 THEN 30 ELSE 0 END +
                   CASE WHEN ABS(c.学分 - base.学分) <= 1 THEN 20 ELSE 0 END +
                   CASE WHEN c.课程名 LIKE N'%' + LEFT(base.课程名, 2) + N'%' THEN 10 ELSE 0 END
               ) AS DECIMAL(5,1)) AS 相似度
        FROM dbo.课程 c
        JOIN dbo.学院 co ON co.学院号 = c.开课学院号
        CROSS JOIN (SELECT 开课学院号, 课程性质, 学分, 课程名 FROM dbo.课程 WHERE 课程号=:cid) base
        WHERE c.课程号 <> :cid AND c.是否开设 = 1
        ORDER BY 相似度 DESC, c.课程号
    """, {"cid": course_id, "lim": limit})


def enrollable(conn: Connection, course_id: str, semester_id: str | None) -> list[dict]:
    where = "AND s.学期号=:sem" if semester_id else ""
    params: dict = {"cid": course_id}
    if semester_id:
        params["sem"] = semester_id
    return query_all(conn, f"""
        SELECT s.教学班号 AS section_id, s.学期号 AS semester_id, t.姓名 AS teacher_name,
               s.上课时间 AS time, s.上课地点 AS location, s.容量 AS capacity,
               s.已选人数 AS selected, s.状态 AS status
        FROM dbo.教学班 s
        LEFT JOIN dbo.教师 t ON t.工号=s.主讲工号
        WHERE s.课程号=:cid AND s.状态=N'可选' {where}
        ORDER BY s.班序
    """, params)
