from __future__ import annotations

import pyodbc
import pytest


def test_rls_fails_closed_and_staff_can_read(db):
    cur = db.cursor()
    cur.execute("EXEC sys.sp_set_session_context @key=N'role', @value=NULL")
    cur.execute("SELECT COUNT(1) FROM dbo.成绩")
    assert cur.fetchone()[0] == 0
    cur.execute("EXEC sys.sp_set_session_context @key=N'role', @value=N'affairs'")
    cur.execute("SELECT COUNT(1) FROM dbo.成绩")
    assert cur.fetchone()[0] > 0


def test_capacity_check_constraint(db):
    cur = db.cursor()
    cur.execute("SELECT TOP 1 教学班号 FROM dbo.教学班 WHERE 已选人数 > 0")
    section_id = cur.fetchone()[0]
    with pytest.raises(pyodbc.Error):
        cur.execute("UPDATE dbo.教学班 SET 已选人数 = 容量 + 1 WHERE 教学班号=?", section_id)
    db.rollback()


def test_self_approval_trigger(db):
    cur = db.cursor()
    cur.execute("SELECT 账号号 FROM dbo.账号 WHERE 用户名='A0000001'")
    account_id = cur.fetchone()[0]
    cur.execute("""INSERT dbo.审批单(业务类型,业务键,提交人账号,状态,当前节点)
                   OUTPUT INSERTED.审批号
                   VALUES ('开课','TEST-SELF',?,'待审批','教务审批')""", account_id)
    approval_id = cur.fetchone()[0]
    with pytest.raises(pyodbc.Error) as exc:
        cur.execute("""INSERT dbo.审批记录(审批号,节点,审批人账号,动作)
                       VALUES (?, '教务审批', ?, '通过')""", approval_id, account_id)
    assert "APPROVAL_SELF" in str(exc.value)
    db.rollback()


def test_published_score_is_locked(db):
    cur = db.cursor()
    cur.execute("EXEC sys.sp_set_session_context @key=N'role', @value=N'affairs'")
    cur.execute("SELECT TOP 1 选课号 FROM dbo.成绩 WHERE 状态='已发布'")
    row = cur.fetchone()
    if row is None:
        pytest.skip("没有已发布成绩")
    enrollment_id = row[0]
    with pytest.raises(pyodbc.Error) as exc:
        cur.execute("UPDATE dbo.成绩 SET 总评 = ISNULL(总评, 0) + 1 WHERE 选课号=?", enrollment_id)
    assert "SCORE_LOCKED" in str(exc.value)
    db.rollback()
