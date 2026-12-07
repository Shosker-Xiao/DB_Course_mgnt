/*
  10_smoke_test.sql — 数据库冒烟：对象数量、函数、约束、触发器、RLS、并发前置
  运行：sqlcmd -S localhost,14330 -U sa -P ... -C -I -b -i db/10_smoke_test.sql
*/
USE CourseMgr;
GO
SET NOCOUNT ON;
GO
DECLARE @n INT;

/* ---------- 对象数量 ---------- */
SELECT @n = COUNT(1) FROM sys.tables
WHERE schema_id = SCHEMA_ID('dbo') AND name <> N'SchemaVersion';
IF @n < 23 THROW 50000, N'SMOKE_TABLES|表数量不足 23', 1;

SELECT @n = COUNT(1) FROM sys.views WHERE schema_id = SCHEMA_ID('dbo');
IF @n < 8 THROW 50000, N'SMOKE_VIEWS|视图数量不足 8', 1;

SELECT @n = COUNT(1) FROM sys.objects
WHERE schema_id = SCHEMA_ID('dbo') AND type IN ('FN', 'IF', 'TF');
IF @n < 8 THROW 50000, N'SMOKE_FUNCTIONS|函数数量不足 8', 1;

SELECT @n = COUNT(1) FROM sys.procedures WHERE schema_id = SCHEMA_ID('dbo');
IF @n < 22 THROW 50000, N'SMOKE_PROCS|存储过程数量不足 22', 1;

SELECT @n = COUNT(1) FROM sys.triggers WHERE parent_id IS NOT NULL;
IF @n <> 7 THROW 50000, N'SMOKE_TRIGGERS|触发器数量不是 7', 1;
PRINT N'[OK] 对象数量：23 表 / 8 视图 / 8+ 函数 / 22+ 过程 / 7 触发器';
GO

/* ---------- 函数 ---------- */
IF (SELECT COUNT(1) FROM dbo.fn_SplitSlots('1:3-4;3:5-6')) <> 2
    THROW 50000, N'SMOKE_SPLIT|fn_SplitSlots 解析错误', 1;
IF dbo.fn_CalcTotal(80, 90, CAST(0.4 AS DECIMAL(3,2))) <> 86.00
    THROW 50000, N'SMOKE_TOTAL|fn_CalcTotal 计算错误', 1;
IF dbo.fn_ToGPA(85) <> 3.70
    THROW 50000, N'SMOKE_GPA|fn_ToGPA 映射错误', 1;
IF dbo.fn_CurrentSemester() IS NULL
    THROW 50000, N'SMOKE_SEMESTER|当前学期缺失', 1;
PRINT N'[OK] 函数：拆分时间、总评、绩点、当前学期';
GO

/* ---------- RLS 失败关闭 ---------- */
DECLARE @n INT;
EXEC sys.sp_set_session_context @key = N'role', @value = NULL;
SELECT @n = COUNT(1) FROM dbo.成绩;
IF @n <> 0 THROW 50000, N'SMOKE_RLS|未设置上下文时成绩未失败关闭', 1;
EXEC sys.sp_set_session_context @key = N'role', @value = N'affairs';
SELECT @n = COUNT(1) FROM dbo.成绩;
IF @n = 0 THROW 50000, N'SMOKE_RLS|教务上下文读不到成绩', 1;
PRINT N'[OK] RLS：未设置上下文返回空，教务可读';
GO

/* ---------- CHECK 约束 ---------- */
BEGIN TRY
    BEGIN TRAN;
    DECLARE @sec INT = (SELECT TOP (1) 教学班号 FROM dbo.教学班 WHERE 已选人数 > 0 ORDER BY 教学班号);
    UPDATE dbo.教学班 SET 已选人数 = 容量 + 1 WHERE 教学班号 = @sec;
    ROLLBACK;
    THROW 50000, N'SMOKE_CHECK|容量 CHECK 未生效', 1;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK;
    IF ERROR_MESSAGE() LIKE N'%SMOKE_CHECK%'
        THROW;
END CATCH;
PRINT N'[OK] CHECK：已选人数不能超过容量';
GO

/* ---------- 四眼原则触发器 ---------- */
BEGIN TRY
    BEGIN TRAN;
    DECLARE @aid BIGINT, @acc INT = (SELECT 账号号 FROM dbo.账号 WHERE 用户名 = 'A0000001');
    INSERT dbo.审批单(业务类型, 业务键, 提交人账号, 状态, 当前节点)
    VALUES ('开课', 'SMOKE-SELF', @acc, '待审批', '教务审批');
    SET @aid = SCOPE_IDENTITY();
    INSERT dbo.审批记录(审批号, 节点, 审批人账号, 动作)
    VALUES (@aid, '教务审批', @acc, '通过');
    ROLLBACK;
    THROW 50000, N'SMOKE_SELF|自审未被触发器拦截', 1;
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK;
    IF ERROR_MESSAGE() LIKE N'%SMOKE_SELF%'
        THROW;
    IF ERROR_MESSAGE() NOT LIKE N'%APPROVAL_SELF%'
        THROW;
END CATCH;
PRINT N'[OK] 触发器：审批人不能是提交人';
GO

/* ---------- 成绩已发布锁定 ---------- */
EXEC sys.sp_set_session_context @key = N'role', @value = N'affairs';
BEGIN TRY
    DECLARE @eid BIGINT = (SELECT TOP (1) 选课号 FROM dbo.成绩 WHERE 状态 = '已发布' ORDER BY 选课号);
    IF @eid IS NULL
        PRINT N'[SKIP] 暂无已发布成绩，跳过锁定测试';
    ELSE
    BEGIN
        BEGIN TRAN;
        UPDATE dbo.成绩 SET 总评 = ISNULL(总评, 0) + 1 WHERE 选课号 = @eid;
        ROLLBACK;
        THROW 50000, N'SMOKE_SCORE_LOCK|已发布成绩可被直接修改', 1;
    END
END TRY
BEGIN CATCH
    IF @@TRANCOUNT > 0 ROLLBACK;
    IF ERROR_MESSAGE() LIKE N'%SMOKE_SCORE_LOCK%'
        THROW;
    IF ERROR_MESSAGE() NOT LIKE N'%SCORE_LOCKED%'
        THROW;
    PRINT N'[OK] 状态机：已发布成绩直接修改被拒绝';
END CATCH;
GO

/* ---------- 满员选课拒绝 ---------- */
EXEC sys.sp_set_session_context @key = N'role', @value = N'affairs';
DECLARE @full INT = (SELECT TOP (1) s.教学班号 FROM dbo.教学班 s
                     WHERE s.学期号 = dbo.fn_CurrentSemester() AND s.状态 = '可选'
                       AND s.已选人数 > 0 ORDER BY s.已选人数 DESC);
IF @full IS NOT NULL
BEGIN
    BEGIN TRY
        BEGIN TRAN;
        UPDATE dbo.教学班 SET 容量 = 已选人数 WHERE 教学班号 = @full;
        EXEC dbo.sp_SelectCourse @学号 = '2026001001', @教学班号 = @full;
        ROLLBACK;
        THROW 50000, N'SMOKE_FULL|满员选课未被拒绝', 1;
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0 ROLLBACK;
        IF ERROR_MESSAGE() LIKE N'%SMOKE_FULL%'
            THROW;
        IF ERROR_MESSAGE() NOT LIKE N'%ENROLL_FULL%'
            THROW;
    END CATCH;
    PRINT N'[OK] 选课：满员返回 ENROLL_FULL';
END
GO
PRINT N'=== 冒烟测试全部通过 ===';
GO
