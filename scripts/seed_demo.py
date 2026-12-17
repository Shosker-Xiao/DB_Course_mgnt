"""
生成课程管理系统演示数据（可重复执行）。

用法：
    python scripts/seed_demo.py --students 2000 --enrollments 20000

连接参数优先取环境变量 CM_DB_HOST / CM_DB_NAME / CM_DB_USER / CM_DB_PASSWORD。
种子需要绕过 RLS 与登录上下文，建议用 sysadmin 权限执行：
- 本机 SQL Server（Windows 集成认证）：`python scripts/seed_demo.py --user trusted`
"""
from __future__ import annotations

import argparse
import os
import random
from datetime import date, datetime, timedelta

import pyodbc

SURNAMES = list("张王李赵陈刘杨黄周吴徐孙马朱胡郭何高林罗郑梁谢宋唐许韩冯邓曹彭曾肖田董袁潘蒋蔡余杜叶程苏魏吕丁任沈姚卢姜崔钟谭陆汪范金石廖贾夏韦付方白邹孟熊秦邱江尹薛闫段雷侯龙史陶黎贺顾毛郝龚邵万钱严覃武戴莫孔向汤")
GIVEN = list("伟芳娜敏静强磊军洋勇艳杰娟涛明超秀霞平刚桂英华玉兰萍红鹏辉建文峰宇泽轩然欣怡宁远航晨阳雪松柏楠琳婷悦瑞琪浩淼鑫哲楷")
GPA_MAP = [(90, 4.0), (85, 3.7), (82, 3.3), (78, 3.0), (75, 2.7),
           (72, 2.3), (68, 2.0), (64, 1.5), (60, 1.0), (0, 0.0)]


def gpa(total: float) -> float:
    for cutoff, point in GPA_MAP:
        if total >= cutoff:
            return point
    return 0.0


def _env(key: str, default: str) -> str:
    """读取环境变量；未设置才用默认值（空字符串是有效值：表示 Windows 集成认证）。"""
    val = os.getenv(key)
    return default if val is None else val


def _flag(value: str, default: bool) -> bool:
    return value.lower() in ("1", "true", "yes", "on") if value else default


def connect(args) -> pyodbc.Connection:
    server = args.host or _env("CM_DB_HOST", "(local)")
    database = args.database or _env("CM_DB_NAME", "CourseMgr")
    user = args.user if args.user is not None else _env("CM_DB_USER", "sa")
    password = args.password if args.password is not None else _env("CM_DB_PASSWORD", "CourseMgr!2026")
    driver = _env("CM_DB_DRIVER", "ODBC Driver 18 for SQL Server")
    encrypt = _flag(_env("CM_DB_ENCRYPT", "false"), False)
    trust = _flag(_env("CM_DB_TRUST_CERT", "true"), True)
    # 用户名传空字符串或 trusted/windows 表示使用 Windows 集成认证（sysadmin 可绕过 RLS）
    auth = f"UID={user};PWD={password};" if user and user.lower() not in ("trusted", "windows") else "Trusted_Connection=yes;"
    conn_str = (
        f"DRIVER={{{driver}}};SERVER={server};DATABASE={database};{auth}"
        f"Encrypt={'yes' if encrypt else 'no'};TrustServerCertificate={'yes' if trust else 'no'};"
        "MARS_Connection=no;"
    )
    conn = pyodbc.connect(conn_str, autocommit=False)
    conn.timeout = 120
    # 成绩表启用了 RLS；种子脚本需要看到全部成绩以判断是否已初始化。
    # 连接本身仍是 sysadmin，设置会话上下文只是让 SELECT 通过 RLS。
    cur = conn.cursor()
    cur.execute("EXEC sys.sp_set_session_context @key=N'role', @value=N'affairs'")
    conn.commit()
    return conn


def fetch(conn, sql: str, *params):
    cur = conn.cursor()
    if params:
        cur.execute(sql, params)
    else:
        cur.execute(sql)
    return cur.fetchall()


def insert_many(conn, sql: str, rows: list[tuple], chunk: int = 500) -> None:
    if not rows:
        return
    cur = conn.cursor()
    cur.fast_executemany = True
    for start in range(0, len(rows), chunk):
        cur.executemany(sql, rows[start:start + chunk])
    conn.commit()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--students", type=int, default=2000)
    parser.add_argument("--enrollments", type=int, default=20000)
    parser.add_argument("--host")
    parser.add_argument("--database")
    parser.add_argument("--user")
    parser.add_argument("--password")
    parser.add_argument("--seed", type=int, default=20261206)
    args = parser.parse_args()

    random.seed(args.seed)
    conn = connect(args)
    cur = conn.cursor()
    cur.execute("SET NOCOUNT ON")

    base_students = fetch(conn, "SELECT COUNT(1) FROM dbo.学生")[0][0]
    if base_students < 10:
        raise SystemExit("基础种子缺失：请先执行 db/08_seed_base.sql")

    # ---------- 1. 学生 ----------
    if base_students < args.students:
        classes = fetch(conn, "SELECT 班号, 年级 FROM dbo.班级 ORDER BY 班号")
        by_year: dict[int, list[str]] = {}
        for cno, year in classes:
            by_year.setdefault(int(year), []).append(cno)
        need = args.students - base_students
        rows = []
        for i in range(need):
            year = 2023 + (i % 4)
            seq = i // 4 + 1
            sid = f"{year}{seq:06d}"
            clist = by_year[year]
            cno = clist[seq % len(clist)]
            name = SURNAMES[i % len(SURNAMES)] + GIVEN[(i * 7) % len(GIVEN)]
            if i % 3 == 0:
                name += GIVEN[(i * 11 + 5) % len(GIVEN)]
            sex = "女" if i % 2 == 0 else "男"
            birth = date(year - 18, (i % 12) + 1, (i % 27) + 1)
            phone = f"139{(i % 90_000_000) + 10_000_000:08d}"
            email = f"s{i + 1:05d}@stu.edu.cn"
            rows.append((sid, name, sex, "演示数据", birth, cno, year, "在读", phone, email))
        insert_many(conn, """
            INSERT dbo.学生(学号,姓名,性别,籍贯,出生日期,班号,入学年份,学籍状态,手机,邮箱)
            VALUES (?,?,?,?,?,?,?,?,?,?)
        """, rows)
        print(f"[students] +{len(rows)}")
    else:
        print("[students] skip (already seeded)")

    all_students = [r[0] for r in fetch(conn, "SELECT 学号 FROM dbo.学生 ORDER BY 学号")]

    # ---------- 2. 教学班 ----------
    # 旧版会为“未开始”学期生成无业务入口的草稿教学班，清理后不再生成。
    # 先清理这些草稿班上的助教任命（含已解除的历史记录），避免 FK 阻塞。
    cur.execute("""
        DELETE t
        FROM dbo.助教任命 t
        JOIN dbo.教学班 s ON s.教学班号 = t.教学班号
        JOIN dbo.学期 sem ON sem.学期号 = s.学期号
        WHERE s.状态 = N'草稿' AND sem.状态 = N'未开始'
          AND NOT EXISTS (SELECT 1 FROM dbo.选课 e WHERE e.教学班号 = s.教学班号)
    """)
    cur.execute("""
        DELETE s
        FROM dbo.教学班 s
        JOIN dbo.学期 sem ON sem.学期号 = s.学期号
        WHERE s.状态 = N'草稿' AND sem.状态 = N'未开始'
          AND NOT EXISTS (SELECT 1 FROM dbo.选课 e WHERE e.教学班号 = s.教学班号)
    """)
    conn.commit()
    if fetch(conn, "SELECT COUNT(1) FROM dbo.教学班")[0][0] == 0:
        courses = fetch(conn, "SELECT 课程号, 开课学院号 FROM dbo.课程 ORDER BY 课程号")
        teachers = fetch(conn, "SELECT 工号, 学院号 FROM dbo.教师 ORDER BY 工号")
        t_by_college: dict[str, list[str]] = {}
        for tid, college in teachers:
            t_by_college.setdefault(college, []).append(tid)
        semesters = fetch(conn, "SELECT 学期号, 是否当前, 状态 FROM dbo.学期 ORDER BY 学期号")
        slots = ["1:1-2", "1:3-4", "2:1-2", "2:3-4", "3:1-2", "3:3-4",
                 "3:5-6", "4:1-2", "4:3-4", "5:1-2", "5:3-4", "5:5-6",
                 "6:1-2", "6:3-4", "7:1-2", "7:3-4"]
        rows = []
        for sem, is_current, sem_state in semesters:
            if sem_state == "未开始":
                continue
            picks: list[tuple[str, str, int]] = []
            for cno, college in courses[:178]:
                picks.append((cno, college, 1))
            for cno, college in courses[:21]:
                picks.append((cno, college, 2))
            picks.append((courses[0][0], courses[0][1], 3))
            state = "可选" if is_current else "已结课"
            for idx, (cno, college, ban) in enumerate(picks):
                teacher = t_by_college[college][idx % len(t_by_college[college])]
                n_slot = 1 if idx % 3 else 2
                chosen = random.sample(slots, n_slot)
                when = ";".join(chosen)
                place = f"教{random.randint(1, 5)}-{random.randint(101, 508)}"
                cap = random.randint(40, 80)
                rows.append((cno, sem, teacher, ban, when, place, cap, state))
        insert_many(conn, """
            INSERT dbo.教学班(课程号,学期号,主讲工号,班序,上课时间,上课地点,容量,状态)
            VALUES (?,?,?,?,?,?,?,?)
        """, rows)
        print(f"[sections] +{len(rows)}")
    else:
        print("[sections] skip (already seeded)")

    # ---------- 3. 演示教师教学班 ----------
    current = fetch(conn, "SELECT 学期号 FROM dbo.学期 WHERE 是否当前 = 1")[0][0]
    cur.execute("""
        UPDATE dbo.教学班 SET 主讲工号 = 'T0000001'
        WHERE 学期号 = ? AND 班序 = 1 AND 课程号 IN ('CS000002','CS000004','CS000006')
    """, current)
    conn.commit()
    sec_db = fetch(conn, """
        SELECT 教学班号 FROM dbo.教学班
        WHERE 学期号=? AND 课程号='CS000006' AND 班序=1
    """, current)
    sec_ds = fetch(conn, """
        SELECT 教学班号 FROM dbo.教学班
        WHERE 学期号=? AND 课程号='CS000002' AND 班序=1
    """, current)
    sec_os = fetch(conn, """
        SELECT 教学班号 FROM dbo.教学班
        WHERE 学期号=? AND 课程号='CS000004' AND 班序=1
    """, current)
    sec_db, sec_ds, sec_os = sec_db[0][0], sec_ds[0][0], sec_os[0][0]

    # ---------- 4. 选课 ----------
    if fetch(conn, "SELECT COUNT(1) FROM dbo.选课")[0][0] < 1000:
        sections = fetch(conn, """
            SELECT 教学班号, 学期号, 课程号, 容量
            FROM dbo.教学班
            WHERE 状态 IN ('可选','已结课')
            ORDER BY 学期号, 教学班号
        """)
        by_sem: dict[str, list[tuple[int, str, int]]] = {}
        for sid, sem, cno, cap in sections:
            by_sem.setdefault(sem, []).append((sid, cno, cap))
        semesters = [s for s in sorted(by_sem) if s <= current][-5:]

        enrolled: set[tuple[str, int]] = set()
        course_seen: set[tuple[str, str, str]] = set()
        section_course = {r[0]: r[2] for r in sections}
        section_sem = {r[0]: r[1] for r in sections}
        section_cap = {r[0]: int(r[3]) for r in sections}
        seat_reserved: dict[int, int] = {}
        batch: list[tuple] = []

        def add(sid: str, sec: int, when: datetime) -> bool:
            if (sid, sec) in enrolled:
                return False
            key = (sid, section_sem[sec], section_course[sec])
            if key in course_seen:
                return False
            if seat_reserved.get(sec, 0) >= section_cap[sec]:
                return False
            enrolled.add((sid, sec))
            course_seen.add(key)
            seat_reserved[sec] = seat_reserved.get(sec, 0) + 1
            batch.append((sid, sec, "正常", "已选", when))
            return True

        # 先放演示学生的指定课程
        demo_past = [("2024-2025-1", "CS000001"), ("2024-2025-2", "CS000002"),
                     ("2025-2026-1", "CS000003"), ("2025-2026-2", "CS000005")]
        for sem, cno in demo_past:
            hit = fetch(conn, """
                SELECT TOP (1) s.教学班号 FROM dbo.教学班 s
                WHERE s.学期号=? AND s.课程号=? AND s.班序=1
            """, sem, cno)
            if hit:
                add("2026001001", hit[0][0], datetime(2024, 8, 20))
        for sec in (sec_db, sec_ds, sec_os):
            add("2026001001", sec, datetime.now())
        for sec in (sec_db,):
            add("2026001002", sec, datetime.now())

        section_cap = {r[0]: int(r[3]) for r in sections}

        target = args.enrollments
        for sem in semesters:
            secs = by_sem[sem]
            for sec, _cno, cap in secs:
                need = min(20, cap - seat_reserved.get(sec, 0))
                tries = 0
                candidates = random.sample(all_students, k=min(len(all_students), need * 6 + 40))
                for sid in candidates:
                    if need <= 0:
                        break
                    if add(sid, sec, datetime.now() - timedelta(days=random.randint(0, 200))):
                        need -= 1
                    tries += 1
                    if tries > 400:
                        break
        insert_many(conn, """
            INSERT dbo.选课(学号,教学班号,选课来源,状态,选课时间)
            VALUES (?,?,?,?,?)
        """, batch)
        print(f"[enrollments] +{len(batch)} (target {target})")
    else:
        print("[enrollments] skip (already seeded)")

    # ---------- 5. 成绩 ----------
    if fetch(conn, "SELECT COUNT(1) FROM dbo.成绩")[0][0] < 1000:
        rows = fetch(conn, """
            SELECT e.选课号, s.学期号, s.教学班号, s.主讲工号, e.学号
            FROM dbo.选课 e
            JOIN dbo.教学班 s ON s.教学班号 = e.教学班号
            WHERE e.状态 = '已选'
        """)
        score_rows = []
        scored = set()
        for eid, sem, _sec, teacher, _sid in rows:
            if sem >= current:
                continue
            if random.random() > 0.90:
                continue
            total = max(0.0, min(100.0, random.gauss(78, 10)))
            total = round(total, 2)
            g = gpa(total)
            score_rows.append((eid, total, total, total, g, "已发布", "教师", teacher,
                               datetime.now(), teacher, datetime.now(), datetime.now()))
            scored.add(eid)
        # 演示学生：4 门方案课程的已发布成绩，保证成绩单与完成度有数据
        demo_scores = fetch(conn, """
            SELECT e.选课号, s.主讲工号
            FROM dbo.选课 e
            JOIN dbo.教学班 s ON s.教学班号 = e.教学班号
            JOIN dbo.课程 c ON c.课程号 = s.课程号
            WHERE e.学号='2026001001' AND s.学期号 < ?
              AND c.课程号 IN ('CS000001','CS000002','CS000003','CS000005')
        """, current)
        totals = {"CS000001": 88, "CS000002": 76, "CS000003": 92, "CS000005": 65}
        for eid, teacher in demo_scores:
            if eid in scored:
                continue
            # 用总评近似对应课程：查询课程号
            cno = fetch(conn, """
                SELECT s.课程号 FROM dbo.选课 e
                JOIN dbo.教学班 s ON s.教学班号=e.教学班号 WHERE e.选课号=?
            """, eid)[0][0]
            total = totals.get(cno, 80)
            score_rows.append((eid, total, total, total, gpa(total), "已发布", "教师", teacher,
                               datetime.now(), teacher, datetime.now(), datetime.now()))
            scored.add(eid)
        # 当前学期：三个演示教学班分别处于待教师审核 / 待教务审核 / 已发布
        current_states = {sec_db: "待教师审核", sec_ds: "待教务审核", sec_os: "已发布"}
        cur_rows = fetch(conn, """
            SELECT e.选课号, s.教学班号 FROM dbo.选课 e
            JOIN dbo.教学班 s ON s.教学班号=e.教学班号
            WHERE e.状态='已选' AND s.教学班号 IN (?,?,?)
        """, sec_db, sec_ds, sec_os)
        for eid, sec in cur_rows:
            total = round(max(30.0, min(100.0, random.gauss(80, 8))), 2)
            state = current_states[sec]
            reviewer = None if state == "待教师审核" else "T0000001"
            review_time = datetime.now() if reviewer else None
            pub = datetime.now() if state == "已发布" else None
            score_rows.append((eid, total, total, total, gpa(total) if state == "已发布" else None,
                               state, "教师", "T0000001", datetime.now(),
                               reviewer, review_time, pub))
            scored.add(eid)
        insert_many(conn, """
            INSERT dbo.成绩(选课号,平时成绩,期末成绩,总评,绩点,状态,录入人类型,录入人工号,
                            录入时间,教师审核人工号,教师审核时间,发布时间)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
        """, score_rows)
        print(f"[scores] +{len(score_rows)}")
    else:
        print("[scores] skip (already seeded)")

    # ---------- 6. 助教任命 ----------
    cur.execute("""
        IF NOT EXISTS (SELECT 1 FROM dbo.助教任命 WHERE 教学班号=? AND 学号='2026001002')
        INSERT dbo.助教任命(教学班号,学号,任命人工号,职责)
        VALUES (?, '2026001002', 'T0000001', N'成绩录入与答疑')
    """, sec_db, sec_db)
    # 已有有效助教任命的学生回填 ta 角色（兼容旧数据/旧任命）。
    cur.execute("""
        DECLARE @NewTA TABLE (账号号 INT);
        INSERT dbo.账号角色(账号号, 角色号, 范围类型, 范围值)
        OUTPUT INSERTED.账号号 INTO @NewTA(账号号)
        SELECT a.账号号, r.角色号, 'SECTION', '0'
        FROM dbo.助教任命 ta
        JOIN dbo.账号 a ON a.学号 = ta.学号
        JOIN dbo.角色 r ON r.角色码 = 'ta'
        WHERE ta.状态 = N'有效'
          AND NOT EXISTS (SELECT 1 FROM dbo.账号角色 ar
                          WHERE ar.账号号 = a.账号号 AND ar.角色号 = r.角色号);
        UPDATE dbo.账号 SET 会话版本 = 会话版本 + 1
        WHERE 账号号 IN (SELECT 账号号 FROM @NewTA);
    """)
    conn.commit()

    # ---------- 7. 演示审批 ----------
    accounts = {r[0]: r[1] for r in fetch(conn, "SELECT 用户名, 账号号 FROM dbo.账号")}
    student_aid = accounts["2026001001"]
    teacher_aid = accounts["T0000001"]
    affairs_aid = accounts["A0000001"]

    # 开课审批：调用存储过程，走真实业务规则；已存在则跳过，保证可重复执行
    existing_open = fetch(conn, """
        SELECT TOP (1) s.教学班号, a.审批号
        FROM dbo.教学班 s
        LEFT JOIN dbo.审批单 a ON a.业务类型=N'开课'
             AND a.业务键=CAST(s.教学班号 AS VARCHAR(20))
        WHERE s.课程号=N'CS000060' AND s.学期号=?
        ORDER BY s.教学班号
    """, current)
    if existing_open:
        print(f"[approval] 开课 skip 教学班={existing_open[0][0]}")
    else:
        cur.execute("""
            DECLARE @sid INT, @aid BIGINT;
            EXEC dbo.sp_OpenSection @教师工号=N'T0000001', @课程号=N'CS000060', @学期号=?,
                 @上课时间=N'2:5-6', @上课地点=N'教3-201', @容量=50, @操作人账号=?,
                 @教学班号=@sid OUTPUT, @审批号=@aid OUTPUT;
            SELECT @sid AS sid, @aid AS aid;
        """, current, teacher_aid)
        while cur.description is None:
            if not cur.nextset():
                break
        row = cur.fetchone()
        conn.commit()
        print(f"[approval] 开课 教学班={row[0]} 审批={row[1]}" if row else "[approval] 开课 skip")

    # 成绩发布审批：直接建单，指向 CS000002 教学班
    cur.execute("""
        IF NOT EXISTS (SELECT 1 FROM dbo.审批单 WHERE 业务类型='成绩发布' AND 业务键=? AND 状态='待审批')
        INSERT dbo.审批单(业务类型,业务键,学期号,提交人账号,状态,当前节点,摘要,幂等键)
        VALUES ('成绩发布', ?, ?, ?, '待审批', '教务审批', N'数据结构 1 班成绩发布申请', ?)
    """, str(sec_ds), str(sec_ds), current, teacher_aid, f"publish-{sec_ds}")
    conn.commit()

    # 特殊选课：挑一个已满且 2026001001 未选的教学班
    full = fetch(conn, """
        SELECT TOP (1) s.教学班号 FROM dbo.教学班 s
        WHERE s.学期号=? AND s.状态='可选' AND s.已选人数 > 0
          AND NOT EXISTS (SELECT 1 FROM dbo.选课 e WHERE e.教学班号=s.教学班号 AND e.学号='2026001001' AND e.状态='已选')
        ORDER BY s.已选人数 DESC
    """, current)
    if full:
        sec_full = full[0][0]
        cur.execute("UPDATE dbo.教学班 SET 容量 = 已选人数 WHERE 教学班号 = ?", sec_full)
        conn.commit()
        if fetch(conn, """
            SELECT COUNT(1) FROM dbo.审批单
            WHERE 业务类型=N'特殊选课'
              AND 业务键=CONCAT('2026001001:', ?) AND 状态=N'待审批'
        """, sec_full)[0][0]:
            print(f"[approval] 特殊选课 skip 教学班={sec_full}")
        else:
            cur.execute("""
                DECLARE @aid BIGINT;
                EXEC dbo.sp_SpecialEnroll @学号=N'2026001001', @教学班号=?, @理由=N'毕业年级补修，容量已满',
                     @操作人=?, @审批号=@aid OUTPUT;
                SELECT @aid;
            """, sec_full, student_aid)
            while cur.description is None:
                if not cur.nextset():
                    break
            print(f"[approval] 特殊选课 教学班={sec_full} 审批={cur.fetchone()[0]}")
            conn.commit()

    # 成绩更正：选一条 2026001001 的已发布成绩
    published = fetch(conn, """
        SELECT TOP (1) g.选课号 FROM dbo.成绩 g
        JOIN dbo.选课 e ON e.选课号=g.选课号
        WHERE e.学号='2026001001' AND g.状态='已发布'
        ORDER BY g.发布时间 DESC
    """)
    if published:
        pending_corr = fetch(conn, """
            SELECT COUNT(1) FROM dbo.审批单
            WHERE 业务类型=N'成绩更正'
              AND 业务键 LIKE CONCAT(?, ':%') AND 状态=N'待审批'
        """, published[0][0])[0][0]
        if pending_corr:
            print(f"[approval] 成绩更正 skip 选课号={published[0][0]}")
        else:
            cur.execute("""
                DECLARE @aid BIGINT;
                EXEC dbo.sp_RequestScoreCorrection @选课号=?, @新分=90, @理由=N'期末卷面复核后更正',
                     @操作人=?, @审批号=@aid OUTPUT;
                SELECT @aid;
            """, published[0][0], student_aid)
            while cur.description is None:
                if not cur.nextset():
                    break
            print(f"[approval] 成绩更正 审批={cur.fetchone()[0]}")
            conn.commit()

    # ---------- 8. 日志 ----------
    if fetch(conn, "SELECT COUNT(1) FROM dbo.操作日志")[0][0] < 50:
        modules = [("auth", "登录"), ("enroll", "选课"), ("grade", "成绩变更"),
                   ("approval", "审批"), ("academic", "开课"), ("nlq", "模糊查询")]
        logs = []
        aids = [student_aid, teacher_aid, affairs_aid, accounts["R0000001"], accounts["admin"]]
        for i in range(200):
            mod, act = modules[i % len(modules)]
            logs.append((aids[i % len(aids)], None, mod, act, None, None,
                         (datetime.now() - timedelta(minutes=random.randint(1, 10080))).replace(microsecond=0),
                         "127.0.0.1", "成功" if i % 10 else "失败", random.randint(2, 90)))
        insert_many(conn, """
            INSERT dbo.操作日志(账号号,请求ID,模块,动作,目标表,目标键,时间,IP,结果,耗时毫秒)
            VALUES (?,?,?,?,?,?,?,?,?,?)
        """, logs)
        login_rows = []
        for i in range(40):
            uid = random.choice(list(accounts.items()))
            login_rows.append((uid[1], uid[0], datetime.now() - timedelta(minutes=random.randint(1, 1440)),
                               "127.0.0.1", "Mozilla/5.0", "成功" if i % 5 else "失败",
                               None if i % 5 else "密码错误"))
        insert_many(conn, """
            INSERT dbo.登录日志(账号号,用户名,时间,IP,UA,结果,原因)
            VALUES (?,?,?,?,?,?,?)
        """, login_rows)
        print("[logs] +200 操作日志, +40 登录日志")
    else:
        print("[logs] skip")

    conn.commit()

    # ---------- 9. 汇总 ----------
    summary = fetch(conn, """
        SELECT (SELECT COUNT(1) FROM dbo.学生) AS 学生,
               (SELECT COUNT(1) FROM dbo.教学班) AS 教学班,
               (SELECT COUNT(1) FROM dbo.选课) AS 选课,
               (SELECT COUNT(1) FROM dbo.成绩) AS 成绩,
               (SELECT COUNT(1) FROM dbo.审批单) AS 审批,
               (SELECT COUNT(1) FROM dbo.操作日志) AS 操作日志
    """)[0]
    print("[summary] 学生={} 教学班={} 选课={} 成绩={} 审批={} 操作日志={}".format(*summary))
    conn.close()


if __name__ == "__main__":
    main()
