/* 06_triggers.sql — 7 个触发器 */
USE CourseMgr;
GO
SET NOCOUNT ON;
GO

/* 1. 同一学期同一课程号只能有一条有效选课（数据库兜底） */
CREATE OR ALTER TRIGGER dbo.trg_Enrollment_NoDuplicateCourse
ON dbo.选课
AFTER INSERT, UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    IF NOT EXISTS (SELECT 1 FROM inserted WHERE 状态 = '已选') RETURN;

    IF EXISTS (
        SELECT 1
        FROM inserted i
        JOIN dbo.教学班 s1 ON s1.教学班号 = i.教学班号
        JOIN dbo.课程 c1 ON c1.课程号 = s1.课程号
        JOIN dbo.选课 e2 ON e2.学号 = i.学号 AND e2.状态 = '已选' AND e2.选课号 <> i.选课号
        JOIN dbo.教学班 s2 ON s2.教学班号 = e2.教学班号
        JOIN dbo.课程 c2 ON c2.课程号 = s2.课程号
        WHERE i.状态 = '已选' AND s1.学期号 = s2.学期号 AND c1.课程号 = c2.课程号
    )
    BEGIN
        THROW 50000, N'ENROLL_DUP_COURSE|同一学期已选同一课程', 1;
    END
END;
GO

/* 2. 容量维护：按选课状态变化增减 已选人数 */
CREATE OR ALTER TRIGGER dbo.trg_Enrollment_SeatCount
ON dbo.选课
AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    IF NOT EXISTS (SELECT 1 FROM inserted) AND NOT EXISTS (SELECT 1 FROM deleted) RETURN;

    ;WITH 变化 AS (
        SELECT 教学班号, SUM(delta) AS delta
        FROM (
            SELECT 教学班号, CASE WHEN 状态 = '已选' THEN 1 ELSE 0 END AS delta FROM inserted
            UNION ALL
            SELECT 教学班号, CASE WHEN 状态 = '已选' THEN -1 ELSE 0 END AS delta FROM deleted
        ) x
        GROUP BY 教学班号
        HAVING SUM(delta) <> 0
    )
    UPDATE s
    SET 已选人数 = s.已选人数 + d.delta, 更新时间 = SYSDATETIME()
    FROM dbo.教学班 s
    JOIN 变化 d ON d.教学班号 = s.教学班号;

    IF EXISTS (SELECT 1 FROM dbo.教学班 WHERE 已选人数 < 0 OR 已选人数 > 容量)
    BEGIN
        THROW 50000, N'ENROLL_FULL|教学班人数越界（容量已满）', 1;
    END
END;
GO

/* 3. 成绩状态机：只允许合法迁移；已发布锁定，更正审批上下文放行 */
CREATE OR ALTER TRIGGER dbo.trg_Score_StatusMachine
ON dbo.成绩
INSTEAD OF UPDATE
AS
BEGIN
    SET NOCOUNT ON;

    IF EXISTS (
        SELECT 1 FROM inserted
        WHERE 状态 IN ('待教师审核', '待教务审核', '已发布')
          AND (平时成绩 IS NULL OR 期末成绩 IS NULL OR 总评 IS NULL)
    )
        THROW 50000, N'SCORE_BAD_STATE|成绩不完整，请退回后补齐平时和期末成绩', 1;

    IF EXISTS (
        SELECT 1
        FROM inserted i
        JOIN deleted d ON i.选课号 = d.选课号
        WHERE NOT (
            i.状态 = d.状态
            OR (d.状态 = '未录入'   AND i.状态 IN ('待教师审核', '待教务审核'))
            OR (d.状态 = '待教师审核' AND i.状态 IN ('待教务审核', '已退回'))
            OR (d.状态 = '待教务审核' AND i.状态 IN ('已发布', '已退回'))
            OR (d.状态 = '已退回'   AND i.状态 = '未录入')
        )
    )
    BEGIN
        THROW 50000, N'SCORE_BAD_STATE|非法的成绩状态迁移', 1;
    END

    IF ISNULL(TRY_CONVERT(INT, SESSION_CONTEXT(N'allow_correction')), 0) <> 1
       AND EXISTS (
            SELECT 1
            FROM inserted i
            JOIN deleted d ON i.选课号 = d.选课号
            WHERE d.状态 = '已发布'
              AND (ISNULL(i.总评, -1) <> ISNULL(d.总评, -1)
                   OR ISNULL(i.平时成绩, -1) <> ISNULL(d.平时成绩, -1)
                   OR ISNULL(i.期末成绩, -1) <> ISNULL(d.期末成绩, -1)
                   OR ISNULL(i.绩点, -1) <> ISNULL(d.绩点, -1))
       )
    BEGIN
        THROW 50000, N'SCORE_LOCKED|已发布成绩不可修改，请走更正流程', 1;
    END

    UPDATE s
    SET s.平时成绩 = i.平时成绩,
        s.期末成绩 = i.期末成绩,
        s.总评 = i.总评,
        s.绩点 = i.绩点,
        s.状态 = i.状态,
        s.录入人类型 = i.录入人类型,
        s.录入人工号 = i.录入人工号,
        s.录入时间 = i.录入时间,
        s.教师审核人工号 = i.教师审核人工号,
        s.教师审核时间 = i.教师审核时间,
        s.教务审核人工号 = i.教务审核人工号,
        s.教务审核时间 = i.教务审核时间,
        s.发布时间 = i.发布时间,
        s.版本号 = CASE WHEN ISNULL(i.版本号, 0) > ISNULL(d.版本号, 0) THEN i.版本号 ELSE ISNULL(d.版本号, 0) + 1 END,
        s.备注 = i.备注
    FROM dbo.成绩 s
    JOIN inserted i ON i.选课号 = s.选课号
    JOIN deleted d ON d.选课号 = s.选课号;

    /* 状态机的写入也要留痕 */
    INSERT dbo.操作日志(账号号, 请求ID, 模块, 动作, 目标表, 目标键, 变更前, 变更后, 结果)
    SELECT TRY_CONVERT(INT, SESSION_CONTEXT(N'account_id')),
           TRY_CONVERT(CHAR(32), SESSION_CONTEXT(N'request_id')),
           'grade', '成绩状态变更', '成绩', CAST(i.选课号 AS VARCHAR(40)),
           (SELECT * FROM deleted d WHERE d.选课号 = i.选课号 FOR JSON PATH, INCLUDE_NULL_VALUES),
           (SELECT * FROM inserted x WHERE x.选课号 = i.选课号 FOR JSON PATH, INCLUDE_NULL_VALUES),
           '成功'
    FROM inserted i;
END;
GO

/* 4. 成绩变更审计（保留触发器以覆盖直接 DML 场景） */
CREATE OR ALTER TRIGGER dbo.trg_Score_WriteAudit
ON dbo.成绩
AFTER INSERT, UPDATE, DELETE
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @aid INT = TRY_CONVERT(INT, SESSION_CONTEXT(N'account_id'));
    DECLARE @rid CHAR(32) = TRY_CONVERT(CHAR(32), SESSION_CONTEXT(N'request_id'));
    IF @aid IS NULL RETURN;

    INSERT dbo.操作日志(账号号, 请求ID, 模块, 动作, 目标表, 目标键, 变更前, 变更后, 结果)
    SELECT @aid, @rid, 'grade', '成绩变更', '成绩', CAST(COALESCE(i.选课号, d.选课号) AS VARCHAR(40)),
           (SELECT * FROM deleted d2 WHERE d2.选课号 = COALESCE(i.选课号, d.选课号) FOR JSON PATH, INCLUDE_NULL_VALUES),
           (SELECT * FROM inserted i2 WHERE i2.选课号 = COALESCE(i.选课号, d.选课号) FOR JSON PATH, INCLUDE_NULL_VALUES),
           '成功'
    FROM (SELECT 选课号 FROM inserted UNION SELECT 选课号 FROM deleted) x
    LEFT JOIN inserted i ON i.选课号 = x.选课号
    LEFT JOIN deleted d ON d.选课号 = x.选课号;
END;
GO

/* 5. 四眼原则：审批人不能是提交人 */
CREATE OR ALTER TRIGGER dbo.trg_Approval_NoSelfApprove
ON dbo.审批记录
AFTER INSERT, UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (
        SELECT 1
        FROM inserted i
        JOIN dbo.审批单 a ON a.审批号 = i.审批号
        WHERE i.审批人账号 = a.提交人账号
    )
    BEGIN
        THROW 50000, N'APPROVAL_SELF|不能审批自己提交的单据', 1;
    END
END;
GO

/* 6. 课程软删除 */
CREATE OR ALTER TRIGGER dbo.trg_Course_SoftDelete
ON dbo.课程
INSTEAD OF DELETE
AS
BEGIN
    SET NOCOUNT ON;

    UPDATE c
    SET c.是否开设 = 0
    FROM dbo.课程 c
    JOIN deleted d ON d.课程号 = c.课程号
    WHERE EXISTS (SELECT 1 FROM dbo.教学班 s WHERE s.课程号 = c.课程号)
       OR EXISTS (SELECT 1 FROM dbo.培养方案课程 pc WHERE pc.课程号 = c.课程号);

    DELETE c
    FROM dbo.课程 c
    JOIN deleted d ON d.课程号 = c.课程号
    WHERE NOT EXISTS (SELECT 1 FROM dbo.教学班 s WHERE s.课程号 = c.课程号)
      AND NOT EXISTS (SELECT 1 FROM dbo.培养方案课程 pc WHERE pc.课程号 = c.课程号);
END;
GO

/* 7. 培养方案学分一致性告警（只告警不阻断，便于分步维护） */
CREATE OR ALTER TRIGGER dbo.trg_PlanCourse_ValidateCredit
ON dbo.培养方案课程
AFTER INSERT, UPDATE
AS
BEGIN
    SET NOCOUNT ON;
    IF EXISTS (
        SELECT 1
        FROM (SELECT DISTINCT 方案号 FROM inserted) x
        JOIN dbo.培养方案 p ON p.方案号 = x.方案号
        WHERE (SELECT SUM(pc.学分) FROM dbo.培养方案课程 pc WHERE pc.方案号 = p.方案号) > p.总学分
    )
    BEGIN
        RAISERROR (N'PLAN_CREDIT_EXCEEDED|方案课程学分之和已超过总学分，请核对', 10, 1) WITH NOWAIT;
    END
END;
GO
