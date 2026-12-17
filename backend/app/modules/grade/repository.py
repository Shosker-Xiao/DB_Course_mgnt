from __future__ import annotations

from sqlalchemy.engine import Connection

from app.core.errors import AppError
from app.db.procs import call_proc, query_all, query_one


def list_scores(conn: Connection, section_id: int, page: int, size: int) -> tuple[list[dict], int]:
    rows = query_all(conn, """
        SELECT e.选课号 AS enrollment_id, st.学号 AS student_id, st.姓名 AS name,
               st.班号 AS class_no, g.平时成绩 AS usual, g.期末成绩 AS final,
               g.总评 AS total, g.绩点 AS gpa, CASE WHEN g.状态=N'未录入' AND g.总评 IS NOT NULL THEN N'待提交'
                    ELSE ISNULL(g.状态, N'未录入') END AS status,
               ISNULL(g.版本号, 0) AS version, g.备注 AS remark,
               g.录入人类型 AS entered_by_type, g.录入人工号 AS entered_by,
               g.教师审核时间 AS teacher_reviewed_at, g.发布时间 AS published_at
        FROM dbo.选课 e
        JOIN dbo.学生 st ON st.学号 = e.学号
        LEFT JOIN dbo.成绩 g ON g.选课号 = e.选课号
        WHERE e.教学班号 = :sid AND e.状态 = N'已选'
        ORDER BY st.学号
        OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY
    """, {"sid": section_id, "off": (max(page, 1) - 1) * size, "lim": size})
    total = query_one(conn, """
        SELECT COUNT(1) AS n FROM dbo.选课
        WHERE 教学班号=:sid AND 状态=N'已选'
    """, {"sid": section_id})["n"]
    return rows, int(total)


def save_score(conn: Connection, section_id: int, enrollment_id: int,
               usual: float | None, final: float | None, operator: int) -> dict:
    result = call_proc(conn, "sp_SaveScore", {
        "教学班号": section_id, "选课号": enrollment_id,
        "平时": usual, "期末": final, "操作人": operator,
    })
    row = result.mappings().first()
    return dict(row) if row else {}


def score_detail(conn: Connection, enrollment_id: int) -> dict | None:
    return query_one(conn, """
        SELECT e.选课号 AS enrollment_id, g.平时成绩 AS usual, g.期末成绩 AS final,
               g.总评 AS total, g.绩点 AS gpa, CASE WHEN g.状态=N'未录入' AND g.总评 IS NOT NULL THEN N'待提交'
                    ELSE ISNULL(g.状态, N'未录入') END AS status,
               ISNULL(g.版本号, 0) AS version, g.备注 AS remark
        FROM dbo.选课 e LEFT JOIN dbo.成绩 g ON g.选课号=e.选课号
        WHERE e.选课号=:eid
    """, {"eid": enrollment_id})


def submit_scores(conn: Connection, section_id: int, operator: int) -> int:
    row = call_proc(conn, "sp_SubmitScores", {"教学班号": section_id, "操作人": operator}).mappings().first()
    return int(row["提交条数"]) if row else 0


def review_teacher(conn: Connection, section_id: int, approve: bool, comment: str,
                   operator: int) -> int:
    row = call_proc(conn, "sp_ReviewScoreTeacher", {
        "教学班号": section_id, "通过": 1 if approve else 0, "意见": comment, "操作人": operator,
    }).mappings().first()
    return int(row["影响条数"]) if row else 0


def review_affairs(conn: Connection, section_id: int, approve: bool, comment: str,
                   operator: int) -> int:
    row = call_proc(conn, "sp_ReviewScoreAffairs", {
        "教学班号": section_id, "通过": 1 if approve else 0, "意见": comment, "操作人": operator,
    }).mappings().first()
    return int(row["影响条数"]) if row else 0


def publish_scores(conn: Connection, section_id: int, operator: int) -> int:
    row = call_proc(conn, "sp_PublishScore", {
        "教学班号": section_id, "操作人": operator,
    }).mappings().first()
    return int(row["发布条数"]) if row else 0


def request_correction(conn: Connection, enrollment_id: int, new_total: float,
                       reason: str, operator: int) -> int:
    result = call_proc(conn, "sp_RequestScoreCorrection", {
        "选课号": enrollment_id, "新分": new_total, "理由": reason, "操作人": operator,
    })
    row = result.mappings().first()
    return int(row["审批号"]) if row else 0


def request_publish(conn: Connection, section_id: int, operator: int) -> int:
    exists = query_one(conn, """
        SELECT 1 AS x FROM dbo.审批单
        WHERE 业务类型='成绩发布' AND 业务键=:key AND 状态='待审批'
    """, {"key": str(section_id)})
    if exists:
        raise AppError("APPROVAL_DONE", 409, "该教学班已有待审批的发布申请")
    count = query_one(conn, """
        SELECT COUNT(1) AS n FROM dbo.选课 e JOIN dbo.成绩 g ON g.选课号=e.选课号
        WHERE e.教学班号=:sid AND e.状态=N'已选' AND g.状态=N'待教务审核'
    """, {"sid": section_id})["n"]
    if not count:
        raise AppError("SCORE_BAD_STATE", 409, "没有待教务审核的成绩")
    row = query_one(conn, """
        INSERT dbo.审批单(业务类型,业务键,学期号,提交人账号,状态,当前节点,摘要,幂等键)
        OUTPUT INSERTED.审批号, INSERTED.学期号
        SELECT N'成绩发布', CAST(:sid AS VARCHAR(20)), s.学期号, :aid, N'待审批', N'教务审批',
               CONCAT(c.课程名, N' ', s.班序, N' 班成绩发布申请'),
               CONCAT('publish-', CONVERT(VARCHAR(36), NEWID()))
        FROM dbo.教学班 s JOIN dbo.课程 c ON c.课程号=s.课程号
        WHERE s.教学班号=:sid
    """, {"sid": section_id, "aid": operator})
    return int(row["审批号"]) if row else 0


def my_grades(conn: Connection, student_id: str, semester_id: str | None) -> list[dict]:
    where = "WHERE 学号 = :sid"
    params: dict = {"sid": student_id}
    if semester_id:
        where += " AND 学期号 = :sem"
        params["sem"] = semester_id
    return query_all(conn, f"""
        SELECT 学期号 AS semester_id, 课程号 AS course_id, 课程名 AS course_name,
               学分 AS credit, 课程性质 AS nature, 教师姓名 AS teacher_name,
               总评 AS total, 绩点 AS gpa, 发布时间 AS published_at, 选课号 AS enrollment_id
        FROM dbo.vw_StudentTranscript
        {where}
        ORDER BY 学期号 DESC, 课程号
    """, params)


def gpa(conn: Connection, student_id: str, semester_id: str | None = None) -> float:
    row = query_one(conn, "SELECT dbo.fn_StudentGPA(:sid, :sem) AS gpa",
                    {"sid": student_id, "sem": semester_id})
    return float(row["gpa"]) if row and row["gpa"] is not None else 0.0


def credits(conn: Connection, student_id: str, semester_id: str | None = None) -> dict:
    where = "AND 学期号 = :sem" if semester_id else ""
    params: dict = {"sid": student_id}
    if semester_id:
        params["sem"] = semester_id
    row = query_one(conn, f"""
        SELECT ISNULL(SUM(学分), 0) AS total,
               ISNULL(SUM(CASE WHEN 总评 >= 60 THEN 学分 ELSE 0 END), 0) AS earned
        FROM dbo.vw_StudentTranscript WHERE 学号=:sid {where}
    """, params)
    return {"total": float(row["total"]), "earned": float(row["earned"])}


def distribution(conn: Connection, section_id: int | None = None,
                 semester_id: str | None = None) -> list[dict]:
    where = ["g.状态 = N'已发布'"]
    params: dict = {}
    if section_id:
        where.append("e.教学班号 = :sid")
        params["sid"] = section_id
    if semester_id:
        where.append("s.学期号 = :sem")
        params["sem"] = semester_id
    return query_all(conn, f"""
        SELECT CASE WHEN g.总评 < 60 THEN N'不及格'
                    WHEN g.总评 < 70 THEN N'60-69'
                    WHEN g.总评 < 80 THEN N'70-79'
                    WHEN g.总评 < 90 THEN N'80-89'
                    ELSE N'90-100' END AS 分数段,
               COUNT(1) AS 人数
        FROM dbo.成绩 g
        JOIN dbo.选课 e ON e.选课号 = g.选课号
        JOIN dbo.教学班 s ON s.教学班号 = e.教学班号
        WHERE {' AND '.join(where)}
        GROUP BY CASE WHEN g.总评 < 60 THEN N'不及格'
                      WHEN g.总评 < 70 THEN N'60-69'
                      WHEN g.总评 < 80 THEN N'70-79'
                      WHEN g.总评 < 90 THEN N'80-89'
                      ELSE N'90-100' END
        ORDER BY 分数段 DESC
    """, params)


def section_score_summary(conn: Connection, section_id: int) -> dict:
    return query_one(conn, """
        SELECT COUNT(1) AS total,
               SUM(CASE WHEN g.状态 IS NULL OR (g.状态=N'未录入' AND g.总评 IS NULL) THEN 1 ELSE 0 END) AS not_entered,
               SUM(CASE WHEN g.状态=N'未录入' AND g.总评 IS NOT NULL THEN 1 ELSE 0 END) AS draft,
               SUM(CASE WHEN g.状态=N'待教师审核' THEN 1 ELSE 0 END) AS pending_teacher,
               SUM(CASE WHEN g.状态=N'待教务审核' THEN 1 ELSE 0 END) AS pending_affairs,
               SUM(CASE WHEN g.状态=N'已发布' THEN 1 ELSE 0 END) AS published,
               SUM(CASE WHEN g.状态=N'已退回' THEN 1 ELSE 0 END) AS returned
        FROM dbo.选课 e LEFT JOIN dbo.成绩 g ON g.选课号=e.选课号
        WHERE e.教学班号=:sid AND e.状态=N'已选'
    """, {"sid": section_id}) or {}
