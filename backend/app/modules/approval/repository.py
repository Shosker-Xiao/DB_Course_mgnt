from __future__ import annotations

from sqlalchemy.engine import Connection

from app.core.errors import AppError
from app.db.procs import call_proc, query_all, query_one


def pending(conn: Connection, page: int, size: int, business_type: str | None = None) -> tuple[list[dict], int]:
    where = "WHERE 状态=N'待审批'"
    params: dict = {}
    if business_type:
        where += " AND 业务类型=:bt"
        params["bt"] = business_type
    rows = query_all(conn, f"""
        SELECT 审批号 AS approval_id, 业务类型 AS business_type, 业务键 AS business_key,
               学期号 AS semester_id, 提交人账号 AS submitter_id, 提交人 AS submitter,
               提交时间 AS submitted_at, 状态 AS status, 当前节点 AS node, 摘要 AS summary
        FROM dbo.vw_PendingApprovals
        {where}
        ORDER BY 提交时间 DESC, 审批号 DESC
        OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY
    """, {**params, "off": (max(page, 1) - 1) * size, "lim": size})
    total = query_one(conn, f"SELECT COUNT(1) AS n FROM dbo.vw_PendingApprovals {where}", params)["n"]
    return rows, int(total)


def detail(conn: Connection, approval_id: int) -> dict:
    row = query_one(conn, """
        SELECT a.审批号 AS approval_id, a.业务类型 AS business_type, a.业务键 AS business_key,
               a.学期号 AS semester_id, a.提交人账号 AS submitter_id,
               COALESCE(p.姓名, acc.用户名) AS submitter, a.提交时间 AS submitted_at,
               a.状态 AS status, a.当前节点 AS node, a.完成时间 AS finished_at,
               a.摘要 AS summary
        FROM dbo.审批单 a
        JOIN dbo.账号 acc ON acc.账号号=a.提交人账号
        LEFT JOIN dbo.学生 p1 ON p1.学号=acc.学号
        LEFT JOIN dbo.教师 p2 ON p2.工号=acc.工号
        LEFT JOIN dbo.教务人员 p3 ON p3.教务号=acc.教务号
        CROSS APPLY (SELECT COALESCE(p1.姓名,p2.姓名,p3.姓名) AS 姓名) p
        WHERE a.审批号=:aid
    """, {"aid": approval_id})
    if not row:
        raise AppError("NOT_FOUND", 404, "审批单不存在")
    logs = query_all(conn, """
        SELECT l.记录号 AS log_id, l.节点 AS node, l.审批人账号 AS actor_id,
               COALESCE(p.姓名, acc.用户名) AS actor, l.动作 AS action,
               l.意见 AS comment, l.时间 AS at
        FROM dbo.审批记录 l
        JOIN dbo.账号 acc ON acc.账号号=l.审批人账号
        LEFT JOIN dbo.学生 p1 ON p1.学号=acc.学号
        LEFT JOIN dbo.教师 p2 ON p2.工号=acc.工号
        LEFT JOIN dbo.教务人员 p3 ON p3.教务号=acc.教务号
        CROSS APPLY (SELECT COALESCE(p1.姓名,p2.姓名,p3.姓名) AS 姓名) p
        WHERE l.审批号=:aid ORDER BY l.记录号
    """, {"aid": approval_id})
    row["timeline"] = logs
    row["business"] = business_summary(conn, row)
    return row


def business_summary(conn: Connection, approval: dict) -> dict | None:
    kind = approval["business_type"]
    key = approval["business_key"]
    if kind == "开课":
        return query_one(conn, """
            SELECT s.教学班号, s.状态, c.课程名, t.姓名 AS 教师, s.上课时间, s.上课地点, s.容量
            FROM dbo.教学班 s JOIN dbo.课程 c ON c.课程号=s.课程号
            LEFT JOIN dbo.教师 t ON t.工号=s.主讲工号
            WHERE s.教学班号=TRY_CONVERT(INT,:key)
        """, {"key": key})
    if kind == "成绩发布":
        return query_one(conn, """
            SELECT s.教学班号, c.课程名, t.姓名 AS 教师, s.学期号,
                   (SELECT COUNT(1) FROM dbo.选课 e JOIN dbo.成绩 g ON g.选课号=e.选课号
                    WHERE e.教学班号=s.教学班号 AND g.状态=N'待教务审核') AS 待发布条数
            FROM dbo.教学班 s JOIN dbo.课程 c ON c.课程号=s.课程号
            LEFT JOIN dbo.教师 t ON t.工号=s.主讲工号
            WHERE s.教学班号=TRY_CONVERT(INT,:key)
        """, {"key": key})
    if kind == "特殊选课":
        parts = key.split(":")
        if len(parts) == 2:
            return query_one(conn, """
                SELECT st.学号, st.姓名 AS 学生, c.课程名, s.教学班号, s.容量, s.已选人数
                FROM dbo.教学班 s JOIN dbo.课程 c ON c.课程号=s.课程号
                JOIN dbo.学生 st ON st.学号=:sid
                WHERE s.教学班号=TRY_CONVERT(INT,:sec)
            """, {"sid": parts[0], "sec": parts[1]})
    if kind == "成绩更正":
        parts = key.split(":")
        if len(parts) == 2:
            return query_one(conn, """
                SELECT e.选课号, st.学号, st.姓名 AS 学生, c.课程名, g.总评 AS 原总评,
                       TRY_CONVERT(DECIMAL(5,2), :new) AS 新总评
                FROM dbo.选课 e JOIN dbo.学生 st ON st.学号=e.学号
                JOIN dbo.教学班 s ON s.教学班号=e.教学班号
                JOIN dbo.课程 c ON c.课程号=s.课程号
                JOIN dbo.成绩 g ON g.选课号=e.选课号
                WHERE e.选课号=TRY_CONVERT(BIGINT,:eid)
            """, {"new": parts[1], "eid": parts[0]})
    return None


def act(conn: Connection, approval_id: int, actor_id: int, action: str, comment: str) -> None:
    row = call_proc(conn, "sp_Approve", {
        "审批号": approval_id, "审批人账号": actor_id,
        "动作": "通过" if action == "approve" else "驳回", "意见": comment,
    }).mappings().first()
    if not row:
        raise AppError("DB_ERROR", 500, "审批未返回结果")
