from __future__ import annotations

from sqlalchemy.engine import Connection

from app.core.errors import AppError
from app.db.procs import (
    call_proc,
    call_proc_multi_out,
    exec_sql,
    query_all,
    query_one,
)


def _paged(conn: Connection, select_sql: str, count_sql: str, params: dict,
           page: int, size: int) -> tuple[list[dict], int]:
    rows = query_all(conn, select_sql, {**params, "off": (max(page, 1) - 1) * size, "lim": size})
    total = query_one(conn, count_sql, params)["n"]
    return rows, int(total)


# ---------- 学院 / 专业 / 班级 / 教师 ----------
def list_colleges(conn: Connection, page: int, size: int) -> tuple[list[dict], int]:
    return _paged(
        conn,
        """SELECT 学院号, 学院名, 院长工号, 办公电话, 是否启用
           FROM dbo.学院 ORDER BY 学院号 OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY""",
        "SELECT COUNT(1) AS n FROM dbo.学院", {}, page, size,
    )


def save_college(conn: Connection, data: dict, college_id: str | None) -> None:
    if college_id:
        exec_sql(conn, "UPDATE dbo.学院 SET 学院名=:name, 院长工号=:dean, 办公电话=:phone WHERE 学院号=:id",
                 {"id": college_id, "name": data["name"], "dean": data.get("dean_id"),
                  "phone": data.get("phone")})
    else:
        exec_sql(conn, "INSERT dbo.学院(学院号,学院名,院长工号,办公电话) VALUES (:id,:name,:dean,:phone)",
                 {"id": data["college_id"], "name": data["name"], "dean": data.get("dean_id"),
                  "phone": data.get("phone")})


def list_majors(conn: Connection, college_id: str | None, page: int, size: int) -> tuple[list[dict], int]:
    where = "WHERE m.学院号 = :cid" if college_id else ""
    params = {"cid": college_id} if college_id else {}
    return _paged(
        conn,
        f"""SELECT m.专业号, m.专业名, m.学院号, c.学院名
            FROM dbo.专业 m JOIN dbo.学院 c ON c.学院号=m.学院号
            {where} ORDER BY m.专业号 OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY""",
        f"SELECT COUNT(1) AS n FROM dbo.专业 m {where}", params, page, size,
    )


def list_classes(conn: Connection, major_id: str | None, page: int, size: int) -> tuple[list[dict], int]:
    where = "WHERE cl.专业号 = :mid" if major_id else ""
    params = {"mid": major_id} if major_id else {}
    return _paged(
        conn,
        f"""SELECT cl.班号, cl.班名, cl.年级, cl.专业号, m.专业名, cl.辅导员工号
            FROM dbo.班级 cl JOIN dbo.专业 m ON m.专业号=cl.专业号
            {where} ORDER BY cl.班号 OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY""",
        f"SELECT COUNT(1) AS n FROM dbo.班级 cl {where}", params, page, size,
    )


def list_teachers(conn: Connection, college_id: str | None, page: int, size: int) -> tuple[list[dict], int]:
    where = "WHERE t.学院号 = :cid" if college_id else ""
    params = {"cid": college_id} if college_id else {}
    return _paged(
        conn,
        f"""SELECT t.工号, t.姓名, t.性别, t.职称, t.学院号, c.学院名, t.邮箱
            FROM dbo.教师 t JOIN dbo.学院 c ON c.学院号=t.学院号
            {where} ORDER BY t.工号 OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY""",
        f"SELECT COUNT(1) AS n FROM dbo.教师 t {where}", params, page, size,
    )


def all_teachers(conn: Connection, college_id: str | None = None) -> list[dict]:
    where = "WHERE t.学院号 = :cid" if college_id else ""
    params = {"cid": college_id} if college_id else {}
    return query_all(conn, f"SELECT t.工号, t.姓名, c.学院名 FROM dbo.教师 t "
                           f"JOIN dbo.学院 c ON c.学院号=t.学院号 {where} ORDER BY t.工号", params)


# ---------- 学生名单 ----------
def list_students(conn: Connection, *, keyword: str | None, class_no: str | None,
                  page: int, size: int) -> tuple[list[dict], int]:
    where = ["1=1"]
    params: dict = {}
    if keyword:
        where.append("(st.学号 LIKE :kw OR st.姓名 LIKE :kw)")
        params["kw"] = f"%{keyword}%"
    if class_no:
        where.append("st.班号 = :class_no")
        params["class_no"] = class_no
    clause = " AND ".join(where)
    return _paged(
        conn,
        f"""SELECT st.学号, st.姓名, st.性别, st.班号, st.入学年份, st.学籍状态,
                   st.手机, st.邮箱, m.专业名, co.学院名
            FROM dbo.学生 st
            JOIN dbo.班级 cl ON cl.班号=st.班号
            JOIN dbo.专业 m ON m.专业号=cl.专业号
            JOIN dbo.学院 co ON co.学院号=m.学院号
            WHERE {clause}
            ORDER BY st.学号 OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY""",
        f"SELECT COUNT(1) AS n FROM dbo.学生 st WHERE {clause}", params, page, size,
    )


# ---------- 课程 ----------
def list_courses(conn: Connection, *, keyword: str | None, college_id: str | None,
                 nature: str | None, page: int, size: int) -> tuple[list[dict], int]:
    where = ["c.是否开设 = 1"]
    params: dict = {}
    if keyword:
        where.append("(c.课程名 LIKE :kw OR c.课程号 LIKE :kw)")
        params["kw"] = f"%{keyword}%"
    if college_id:
        where.append("c.开课学院号 = :cid")
        params["cid"] = college_id
    if nature:
        where.append("c.课程性质 = :nature")
        params["nature"] = nature
    clause = " AND ".join(where)
    return _paged(
        conn,
        f"""SELECT c.课程号, c.课程名, c.学分, c.学时, c.课程性质, c.开课学院号,
                   co.学院名 AS 开课学院, c.是否开设
            FROM dbo.课程 c JOIN dbo.学院 co ON co.学院号=c.开课学院号
            WHERE {clause}
            ORDER BY c.课程号 OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY""",
        f"SELECT COUNT(1) AS n FROM dbo.课程 c WHERE {clause}", params, page, size,
    )


def all_courses(conn: Connection) -> list[dict]:
    return query_all(conn, """
        SELECT c.课程号, c.课程名, c.学分, c.课程性质, co.学院名
        FROM dbo.课程 c JOIN dbo.学院 co ON co.学院号=c.开课学院号
        WHERE c.是否开设=1 ORDER BY c.课程号
    """)


def course_detail(conn: Connection, course_id: str) -> dict | None:
    return query_one(conn, """
        SELECT c.课程号, c.课程名, c.学分, c.学时, c.课程性质, c.开课学院号, c.是否开设,
               co.学院名 AS 开课学院
        FROM dbo.课程 c JOIN dbo.学院 co ON co.学院号=c.开课学院号
        WHERE c.课程号 = :id
    """, {"id": course_id})


def save_course(conn: Connection, data: dict, course_id: str | None) -> None:
    if course_id:
        exec_sql(conn, """
            UPDATE dbo.课程 SET 课程名=:name, 学分=:credit, 学时=:hours,
                   课程性质=:nature, 开课学院号=:college
            WHERE 课程号=:id
        """, {"id": course_id, "name": data["name"], "credit": data["credit"],
              "hours": data["hours"], "nature": data["nature"], "college": data["college_id"]})
    else:
        exec_sql(conn, """
            INSERT dbo.课程(课程号,课程名,学分,学时,课程性质,开课学院号)
            VALUES (:id,:name,:credit,:hours,:nature,:college)
        """, {"id": data["course_id"], "name": data["name"], "credit": data["credit"],
              "hours": data["hours"], "nature": data["nature"], "college": data["college_id"]})


def delete_course(conn: Connection, course_id: str) -> None:
    n = exec_sql(conn, "DELETE dbo.课程 WHERE 课程号=:id", {"id": course_id})
    if n == 0:
        raise AppError("NOT_FOUND", 404, "课程不存在")


# ---------- 学期 ----------
def list_semesters(conn: Connection) -> list[dict]:
    return query_all(conn, """
        SELECT 学期号, 学年, 学期序, 选课开始, 选课结束, 教学开始, 教学结束, 是否当前, 状态
        FROM dbo.学期 ORDER BY 学期号 DESC
    """)


def current_semester(conn: Connection) -> dict | None:
    return query_one(conn, "SELECT TOP (1) * FROM dbo.学期 WHERE 是否当前=1 ORDER BY 学期号 DESC")


def create_semester(conn: Connection, data: dict) -> None:
    exec_sql(conn, """
        INSERT dbo.学期(学期号,学年,学期序,选课开始,选课结束,教学开始,教学结束,是否当前,状态)
        VALUES (:sid,:year,:term,:es,:ee,:ts,:te,0,:state)
    """, {"sid": data["semester_id"], "year": data["year"], "term": data["term"],
          "es": data["enroll_start"], "ee": data["enroll_end"],
          "ts": data["teach_start"], "te": data["teach_end"], "state": "未开始"})


def set_current_semester(conn: Connection, semester_id: str) -> None:
    if not query_one(conn, "SELECT 1 AS x FROM dbo.学期 WHERE 学期号=:sid", {"sid": semester_id}):
        raise AppError("NOT_FOUND", 404, "学期不存在")
    exec_sql(conn, "UPDATE dbo.学期 SET 是否当前=0 WHERE 是否当前=1")
    exec_sql(conn, "UPDATE dbo.学期 SET 是否当前=1 WHERE 学期号=:sid", {"sid": semester_id})


# ---------- 教学班 ----------
SECTION_SELECT = """
    SELECT s.教学班号, s.课程号, c.课程名, c.学分, c.课程性质, co.学院名,
           s.学期号, s.主讲工号, t.姓名 AS 教师姓名, s.班序, s.上课时间, s.上课地点,
           s.容量, s.已选人数, CAST(s.容量 - s.已选人数 AS SMALLINT) AS 剩余, s.状态,
           CASE WHEN :student IS NOT NULL AND EXISTS (
                    SELECT 1 FROM dbo.选课 e2
                    WHERE e2.教学班号 = s.教学班号 AND e2.学号 = :student AND e2.状态 = N'已选')
                THEN 1 ELSE 0 END AS 已选,
           CASE WHEN :student IS NULL THEN 0
                ELSE dbo.fn_CheckTimeConflict(:student, s.教学班号) END AS 冲突
    FROM dbo.教学班 s
    JOIN dbo.课程 c ON c.课程号 = s.课程号
    JOIN dbo.学院 co ON co.学院号 = c.开课学院号
    LEFT JOIN dbo.教师 t ON t.工号 = s.主讲工号
"""


def list_sections(conn: Connection, *, actor_role: str, student_id: str | None,
                  teacher_id: str | None, semester_id: str | None, course_id: str | None,
                  keyword: str | None, status: str | None, page: int, size: int,
                  nature: str | None = None) -> tuple[list[dict], int]:
    where = ["1=1"]
    params: dict = {"student": student_id}
    if semester_id:
        where.append("s.学期号 = :sem")
        params["sem"] = semester_id
    if course_id:
        where.append("s.课程号 = :cid")
        params["cid"] = course_id
    if nature:
        where.append("c.课程性质 = :nature")
        params["nature"] = nature
    if keyword:
        where.append("(c.课程名 LIKE :kw OR c.课程号 LIKE :kw OR t.姓名 LIKE :kw)")
        params["kw"] = f"%{keyword}%"
    if status:
        where.append("s.状态 = :status")
        params["status"] = status
    if actor_role == "teacher" and teacher_id:
        where.append("s.主讲工号 = :tid")
        params["tid"] = teacher_id
    elif actor_role == "ta" and student_id:
        where.append("""EXISTS (SELECT 1 FROM dbo.助教任命 ta
                        WHERE ta.教学班号 = s.教学班号 AND ta.学号 = :sid AND ta.状态 = N'有效')""")
        params["sid"] = student_id
    clause = " AND ".join(where)
    rows = query_all(
        conn,
        SECTION_SELECT + f" WHERE {clause} ORDER BY s.学期号 DESC, s.课程号, s.班序 "
        "OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY",
        {**params, "off": (max(page, 1) - 1) * size, "lim": size},
    )
    total = query_one(
        conn,
        f"""SELECT COUNT(1) AS n FROM dbo.教学班 s
            JOIN dbo.课程 c ON c.课程号=s.课程号
            LEFT JOIN dbo.教师 t ON t.工号=s.主讲工号
            WHERE {clause}""",
        params,
    )["n"]
    return rows, int(total)


def section_detail(conn: Connection, section_id: int, student_id: str | None = None) -> dict | None:
    return query_one(conn, SECTION_SELECT + " WHERE s.教学班号 = :sid",
                     {"sid": section_id, "student": student_id})


def open_section(conn: Connection, teacher_id: str, course_id: str, semester_id: str,
                 time: str, location: str, capacity: int, operator: int) -> dict:
    result = call_proc_multi_out(
        conn, "sp_OpenSection",
        {"教师工号": teacher_id, "课程号": course_id, "学期号": semester_id,
         "上课时间": time, "上课地点": location, "容量": capacity, "操作人账号": operator},
        {"教学班号": "INT", "审批号": "BIGINT"},
    )
    row = result.mappings().first()
    if not row:
        raise AppError("DB_ERROR", 500, "开课申请未返回结果")
    return dict(row)


def assign_teacher(conn: Connection, section_id: int, teacher_id: str, operator: int) -> None:
    call_proc(conn, "sp_AssignTeacher", {"教学班号": section_id, "教师工号": teacher_id,
                                        "操作人账号": operator})
