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


def test_published_gpa_is_locked(db):
    cur = db.cursor()
    cur.execute("EXEC sys.sp_set_session_context @key=N'role', @value=N'affairs'")
    cur.execute("SELECT TOP 1 选课号 FROM dbo.成绩 WHERE 状态='已发布'")
    row = cur.fetchone()
    if row is None:
        pytest.skip("没有已发布成绩")
    with pytest.raises(pyodbc.Error) as exc:
        cur.execute("UPDATE dbo.成绩 SET 绩点 = ISNULL(绩点, 0) + 1 WHERE 选课号=?", row[0])
    assert "SCORE_LOCKED" in str(exc.value)
    db.rollback()


def test_special_enroll_idempotency_and_reapply(db):
    cur = db.cursor()
    cur.execute("SELECT 账号号 FROM dbo.账号 WHERE 用户名='2026001001'")
    account_id = cur.fetchone()[0]
    cur.execute("""
        SELECT TOP 1 s.教学班号
        FROM dbo.教学班 s
        WHERE s.状态 = N'可选'
          AND NOT EXISTS (SELECT 1 FROM dbo.选课 e
                          WHERE e.学号='2026001001' AND e.教学班号=s.教学班号 AND e.状态=N'已选')
          AND NOT EXISTS (SELECT 1 FROM dbo.审批单 a
                          WHERE a.业务类型=N'特殊选课'
                            AND a.业务键=CONCAT('2026001001:', s.教学班号)
                            AND a.状态=N'待审批')
        ORDER BY s.教学班号
    """)
    row = cur.fetchone()
    if row is None:
        pytest.skip("没有可申请特殊选课的教学班")
    section_id = row[0]

    def apply(request_id: str) -> int:
        cur.execute("""
            DECLARE @aid BIGINT;
            EXEC dbo.sp_SpecialEnroll @学号=?, @教学班号=?, @理由=N'回归测试',
                 @操作人=?, @请求ID=?, @审批号=@aid OUTPUT;
            SELECT @aid AS aid;
        """, "2026001001", section_id, account_id, request_id)
        first = cur.fetchone()
        value = int(first[0])
        while cur.nextset():
            pass
        return value

    first_id = apply("pytest-special-A")
    assert apply("pytest-special-A") == first_id  # 同一请求重试不重复建单
    cur.execute("UPDATE dbo.审批单 SET 状态=N'已驳回' WHERE 审批号=?", first_id)
    second_id = apply("pytest-special-B")
    assert second_id != first_id  # 驳回后可重新申请
    db.rollback()
