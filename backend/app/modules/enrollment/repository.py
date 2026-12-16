from __future__ import annotations

from sqlalchemy.engine import Connection

from app.core.errors import AppError
from app.db.procs import call_proc, call_proc_multi_out, query_all, query_one


def select_course(conn: Connection, student_id: str, section_id: int, operator: int) -> dict:
    result = call_proc_multi_out(
        conn, "sp_SelectCourse",
        {"学号": student_id, "教学班号": section_id, "操作人": operator},
        {"选课号": "BIGINT"},
    )
    row = result.mappings().first()
    if not row:
        raise AppError("DB_ERROR", 500, "选课未返回结果")
    return dict(row)


def drop_course(conn: Connection, student_id: str, enrollment_id: int, operator: int) -> dict:
    result = call_proc(conn, "sp_DropCourse", {
        "学号": student_id, "选课号": enrollment_id, "操作人": operator,
    })
    row = result.mappings().first()
    return dict(row) if row else {"选课号": enrollment_id, "状态": "已退"}


def special_enroll(conn: Connection, student_id: str, section_id: int, reason: str,
                   operator: int,
                   idempotency_key: str | None = None) -> tuple[int, str]:
    params = {"学号": student_id, "教学班号": section_id, "理由": reason, "操作人": operator}
    if idempotency_key:
        params["请求ID"] = idempotency_key
    result = call_proc_multi_out(
        conn, "sp_SpecialEnroll", params, {"审批号": "BIGINT"},
    )
    row = result.mappings().first()
    if not row:
        return 0, "待审批"
    return int(row["审批号"]), str(row.get("状态") or "待审批")


def enrollment_owner(conn: Connection, enrollment_id: int) -> dict | None:
    return query_one(conn, """
        SELECT e.选课号, e.学号, e.教学班号, e.状态, s.学期号
        FROM dbo.选课 e JOIN dbo.教学班 s ON s.教学班号 = e.教学班号
        WHERE e.选课号 = :eid
    """, {"eid": enrollment_id})


def my_schedule(conn: Connection, student_id: str, semester_id: str | None) -> list[dict]:
    where = "WHERE 学号 = :sid"
    params: dict = {"sid": student_id}
    if semester_id:
        where += " AND 学期号 = :sem"
        params["sem"] = semester_id
    return query_all(conn, f"""
        SELECT 选课号 AS enrollment_id, 教学班号 AS section_id, 课程号 AS course_id,
               课程名 AS course_name, 学分 AS credit, 教师姓名 AS teacher_name,
               上课时间 AS time, 上课地点 AS location, 学期号 AS semester_id,
               开课学院 AS college
        FROM (
            SELECT v.选课号, v.教学班号, v.课程号, v.课程名, v.学分, v.教师姓名,
                   v.上课时间, v.上课地点, v.学期号, co.学院名 AS 开课学院
            FROM dbo.vw_StudentSchedule v
            JOIN dbo.课程 c ON c.课程号 = v.课程号
            JOIN dbo.学院 co ON co.学院号 = c.开课学院号
            {where}
        ) t
        ORDER BY 学期号 DESC, 课程号
    """, params)


def roster(conn: Connection, section_id: int, *, ta_view: bool) -> list[dict]:
    view = "vw_TASectionRoster" if ta_view else "vw_TeacherSectionRoster"
    columns = ("教学班号, 选课号 AS enrollment_id, 学号 AS student_id, 姓名 AS name, "
               "班号 AS class_no, 选课状态 AS status")
    if not ta_view:
        columns += ", 手机 AS phone, 邮箱 AS email"
    return query_all(conn, f"SELECT {columns} FROM dbo.{view} "
                           "WHERE 教学班号=:sid ORDER BY 学号", {"sid": section_id})
