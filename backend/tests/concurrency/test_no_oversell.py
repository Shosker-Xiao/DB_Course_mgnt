from __future__ import annotations

import threading

import pyodbc
import pytest
from tests.conftest import conn_string


@pytest.fixture()
def race_section(sa_conn):
    cur = sa_conn.cursor()
    cur.execute("SELECT 学期号 FROM dbo.学期 WHERE 是否当前=1")
    semester = cur.fetchone()[0]
    cur.execute("DELETE FROM dbo.选课 WHERE 教学班号 IN (SELECT 教学班号 FROM dbo.教学班 WHERE 课程号='ZZ000001')")
    cur.execute("DELETE FROM dbo.教学班 WHERE 课程号='ZZ000001'")
    cur.execute("DELETE FROM dbo.课程 WHERE 课程号='ZZ000001'")
    cur.execute("""INSERT dbo.课程(课程号,课程名,学分,学时,课程性质,开课学院号)
                   VALUES ('ZZ000001', N'并发测试课程', 2.0, 32, '选修', 'C001')""")
    slots = ["7:9-10", "6:9-10", "5:9-10", "4:9-10", "3:9-10"]
    chosen = None
    for slot in slots:
        cur.execute("""INSERT dbo.教学班(课程号,学期号,主讲工号,班序,上课时间,上课地点,容量,状态)
                       OUTPUT INSERTED.教学班号
                       VALUES ('ZZ000001', ?, 'T0000001', 1, ?, N'并发测试教室', 1, N'可选')""",
                    semester, slot)
        sec_id = cur.fetchone()[0]
        cur.execute("SELECT dbo.fn_CheckTimeConflict('2026001001', ?), dbo.fn_CheckTimeConflict('2026001002', ?)",
                    sec_id, sec_id)
        c1, c2 = cur.fetchone()
        if c1 == 0 and c2 == 0:
            chosen = sec_id
            break
        cur.execute("DELETE FROM dbo.教学班 WHERE 教学班号=?", sec_id)
    if not chosen:
        pytest.skip("找不到同时不冲突的时间段")
    yield chosen
    cur.execute("DELETE FROM dbo.选课 WHERE 教学班号=?", chosen)
    cur.execute("DELETE FROM dbo.教学班 WHERE 教学班号=?", chosen)
    cur.execute("DELETE FROM dbo.课程 WHERE 课程号='ZZ000001'")


def test_no_oversell(race_section):
    section_id = race_section
    barrier = threading.Barrier(2)
    results: list[str] = []
    lock = threading.Lock()

    def worker(student_id: str) -> None:
        conn = pyodbc.connect(conn_string(), autocommit=True)
        try:
            cur = conn.cursor()
            barrier.wait(timeout=10)
            cur.execute("EXEC dbo.sp_SelectCourse @学号=?, @教学班号=?", student_id, section_id)
            cur.fetchall()
            with lock:
                results.append("ok")
        except pyodbc.Error as exc:
            message = str(exc)
            with lock:
                results.append("ENROLL_FULL" if "ENROLL_FULL" in message else "OTHER")
        finally:
            conn.close()

    threads = [threading.Thread(target=worker, args=(sid,))
               for sid in ("2026001001", "2026001002")]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)

    assert results.count("ok") == 1, results
    assert "ENROLL_FULL" in results, results
    conn = pyodbc.connect(conn_string(), autocommit=True)
    try:
        cur = conn.cursor()
        cur.execute("SELECT 已选人数 FROM dbo.教学班 WHERE 教学班号=?", section_id)
        assert cur.fetchone()[0] == 1
    finally:
        conn.close()
