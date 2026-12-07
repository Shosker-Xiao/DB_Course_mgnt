from __future__ import annotations

from sqlalchemy.engine import Connection

from app.core.errors import AppError
from app.core.permissions import Actor, RoleGrant
from app.core.security import read_session
from app.db.procs import query_all, query_one

ROLE_PRIORITY = ["sysadmin", "affairs", "auditor", "teacher", "student", "ta"]


def primary_role(codes: list[str]) -> str:
    for candidate in ROLE_PRIORITY:
        if candidate in codes:
            return candidate
    return codes[0] if codes else "student"


def load_actor(conn: Connection, token: str) -> Actor:
    data = read_session(token)
    account_id = int(data.get("aid", 0))
    account = query_one(
        conn,
        """
        SELECT a.账号号, a.用户名, a.状态, a.会话版本, a.学号, a.工号, a.教务号,
               COALESCE(st.姓名, t.姓名, af.姓名, a.用户名) AS 姓名,
               COALESCE(m.学院号, t.学院号) AS 学院号
        FROM dbo.账号 a
        LEFT JOIN dbo.学生 st ON st.学号 = a.学号
        LEFT JOIN dbo.班级 cl ON cl.班号 = st.班号
        LEFT JOIN dbo.专业 m ON m.专业号 = cl.专业号
        LEFT JOIN dbo.教师 t ON t.工号 = a.工号
        LEFT JOIN dbo.教务人员 af ON af.教务号 = a.教务号
        WHERE a.账号号 = :aid
        """,
        {"aid": account_id},
    )
    if not account:
        raise AppError("AUTH_INVALID", 401, "账号不存在")
    if account["状态"] != "正常":
        raise AppError("AUTH_PENDING" if account["状态"] == "待审核" else "AUTH_INVALID",
                       403 if account["状态"] == "待审核" else 401,
                       "账号不可用")
    if int(account["会话版本"]) != int(data.get("ver", -1)):
        raise AppError("AUTH_INVALID", 401, "会话已失效，请重新登录")

    role_rows = query_all(
        conn,
        """
        SELECT r.角色码, r.角色名, ar.范围类型, ar.范围值
        FROM dbo.账号角色 ar
        JOIN dbo.角色 r ON r.角色号 = ar.角色号
        WHERE ar.账号号 = :aid
          AND (ar.失效时间 IS NULL OR ar.失效时间 > SYSDATETIME())
        """,
        {"aid": account_id},
    )
    if not role_rows:
        raise AppError("AUTH_FORBIDDEN", 403, "账号未授予任何角色")

    grants = [
        RoleGrant(role_code=r["角色码"], role_name=r["角色名"],
                  scope_type=r["范围类型"], scope_value=r["范围值"])
        for r in role_rows
    ]
    current_role = str(data.get("role") or "")
    if current_role not in {g.role_code for g in grants}:
        raise AppError("AUTH_INVALID", 401, "角色已变更，请重新登录")

    perms = query_all(
        conn,
        """
        SELECT p.权限码
        FROM dbo.角色权限 rp
        JOIN dbo.角色 r ON r.角色号 = rp.角色号
        JOIN dbo.权限 p ON p.权限号 = rp.权限号
        WHERE r.角色码 = :role
        """,
        {"role": current_role},
    )
    return Actor(
        account_id=account["账号号"],
        username=account["用户名"],
        name=account["姓名"],
        roles=grants,
        current_role=current_role,
        permissions={p["权限码"] for p in perms},
        student_id=account["学号"],
        teacher_id=account["工号"],
        staff_id=account["教务号"],
        college_id=account["学院号"],
        session_version=int(account["会话版本"]),
    )
