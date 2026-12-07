from __future__ import annotations

from sqlalchemy.engine import Connection

from app.core.errors import AppError
from app.db.procs import call_proc, call_proc_out, exec_sql, query_all, query_one


def login_account(conn: Connection, username: str, ip: str, ua: str) -> dict | None:
    result = call_proc(conn, "sp_Login", {"用户名": username, "IP": ip, "UA": ua})
    row = result.mappings().first()
    return dict(row) if row else None


def login_result(conn: Connection, account_id: int, ok: bool, ip: str, ua: str,
                 reason: str | None = None) -> None:
    call_proc(conn, "sp_LoginResult", {
        "账号号": account_id, "成功": 1 if ok else 0, "IP": ip, "UA": ua, "原因": reason,
    })


def logout(conn: Connection, account_id: int, ip: str, ua: str) -> None:
    call_proc(conn, "sp_Logout", {"账号号": account_id, "IP": ip, "UA": ua})


def change_password(conn: Connection, account_id: int, password_hash: str) -> None:
    call_proc(conn, "sp_ChangePassword", {"账号号": account_id, "新哈希": password_hash})


def register_student(conn: Connection, student_id: str, name: str, username: str,
                     password_hash: str) -> int:
    return call_proc_out(conn, "sp_RegisterStudent", {
        "学号": student_id, "姓名": name, "用户名": username, "哈希": password_hash,
    }, "账号号", "INT")


def profile(conn: Connection, account_id: int) -> dict | None:
    return query_one(
        conn,
        """
        SELECT a.账号号, a.用户名, a.密码哈希, a.人员类型, a.学号, a.工号, a.教务号,
               a.状态, a.失败次数, a.会话版本,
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


def grants(conn: Connection, account_id: int) -> list[dict]:
    return query_all(
        conn,
        """
        SELECT r.角色码, r.角色名, ar.范围类型, ar.范围值
        FROM dbo.账号角色 ar
        JOIN dbo.角色 r ON r.角色号 = ar.角色号
        WHERE ar.账号号 = :aid
          AND (ar.失效时间 IS NULL OR ar.失效时间 > SYSDATETIME())
        ORDER BY r.角色号
        """,
        {"aid": account_id},
    )


def permissions_for_role(conn: Connection, role: str) -> list[str]:
    rows = query_all(
        conn,
        """
        SELECT p.权限码 FROM dbo.角色权限 rp
        JOIN dbo.角色 r ON r.角色号 = rp.角色号
        JOIN dbo.权限 p ON p.权限号 = rp.权限号
        WHERE r.角色码 = :role
        ORDER BY p.权限码
        """,
        {"role": role},
    )
    return [r["权限码"] for r in rows]


def update_hash(conn: Connection, account_id: int, password_hash: str) -> None:
    exec_sql(conn, "UPDATE dbo.账号 SET 密码哈希=:h, 哈希参数='argon2id' WHERE 账号号=:aid",
             {"h": password_hash, "aid": account_id})


def list_users(conn: Connection, *, keyword: str | None, status: str | None,
               person_type: str | None, page: int, size: int) -> tuple[list[dict], int]:
    where = ["1=1"]
    params: dict = {}
    if keyword:
        where.append("(a.用户名 LIKE :kw OR COALESCE(st.姓名,t.姓名,af.姓名) LIKE :kw)")
        params["kw"] = f"%{keyword}%"
    if status:
        where.append("a.状态 = :st")
        params["st"] = status
    if person_type:
        where.append("a.人员类型 = :pt")
        params["pt"] = person_type
    clause = " AND ".join(where)
    base = f"""
        FROM dbo.账号 a
        LEFT JOIN dbo.学生 st ON st.学号 = a.学号
        LEFT JOIN dbo.教师 t ON t.工号 = a.工号
        LEFT JOIN dbo.教务人员 af ON af.教务号 = a.教务号
        WHERE {clause}
    """
    total = query_one(conn, f"SELECT COUNT(1) AS n {base}", params)["n"]
    rows = query_all(
        conn,
        f"""
        SELECT a.账号号, a.用户名, a.人员类型,
               COALESCE(st.姓名, t.姓名, af.姓名) AS 姓名,
               a.状态, a.上次登录,
               STUFF((SELECT ',' + r.角色码 FROM dbo.账号角色 ar
                      JOIN dbo.角色 r ON r.角色号 = ar.角色号
                      WHERE ar.账号号 = a.账号号
                      FOR XML PATH(''), TYPE).value('.', 'NVARCHAR(MAX)'), 1, 1, '') AS 角色
        {base}
        ORDER BY a.账号号
        OFFSET :off ROWS FETCH NEXT :lim ROWS ONLY
        """,
        {**params, "off": (max(page, 1) - 1) * size, "lim": size},
    )
    return rows, int(total)


def set_user_status(conn: Connection, account_id: int, status: str) -> None:
    if not query_one(conn, "SELECT 1 AS x FROM dbo.账号 WHERE 账号号=:aid", {"aid": account_id}):
        raise AppError("NOT_FOUND", 404, "账号不存在")
    exec_sql(conn, "UPDATE dbo.账号 SET 状态=:s WHERE 账号号=:aid", {"s": status, "aid": account_id})


def assign_role(conn: Connection, account_id: int, role_code: str, action: str,
                scope_type: str, scope_value: str) -> None:
    role = query_one(conn, "SELECT 角色号 FROM dbo.角色 WHERE 角色码=:r", {"r": role_code})
    if not role:
        raise AppError("NOT_FOUND", 404, "角色不存在")
    if action == "grant":
        exec_sql(
            conn,
            """
            IF NOT EXISTS (SELECT 1 FROM dbo.账号角色 WHERE 账号号=:aid AND 角色号=:rid AND 范围值=:sv)
                INSERT dbo.账号角色(账号号, 角色号, 范围类型, 范围值)
                VALUES (:aid, :rid, :st, :sv)
            ELSE
                UPDATE dbo.账号角色 SET 范围类型=:st, 失效时间=NULL
                WHERE 账号号=:aid AND 角色号=:rid AND 范围值=:sv
            """,
            {"aid": account_id, "rid": role["角色号"], "st": scope_type, "sv": scope_value},
        )
    else:
        exec_sql(
            conn,
            "DELETE dbo.账号角色 WHERE 账号号=:aid AND 角色号=:rid AND 范围值=:sv",
            {"aid": account_id, "rid": role["角色号"], "sv": scope_value},
        )


def list_roles(conn: Connection) -> list[dict]:
    return query_all(
        conn,
        """
        SELECT r.角色码, r.角色名, r.说明,
               STUFF((SELECT ',' + p.权限码 FROM dbo.角色权限 rp
                      JOIN dbo.权限 p ON p.权限号 = rp.权限号
                      WHERE rp.角色号 = r.角色号
                      ORDER BY p.权限码
                      FOR XML PATH(''), TYPE).value('.', 'NVARCHAR(MAX)'), 1, 1, '') AS 权限
        FROM dbo.角色 r ORDER BY r.角色号
        """,
    )
