/* 05_procedures/04_grade.sql — 成绩录入、审核、发布、更正 */
USE CourseMgr;
GO
SET NOCOUNT ON;
GO

CREATE OR ALTER PROCEDURE dbo.sp_SaveScore
    @教学班号 INT,
    @选课号   BIGINT,
    @平时     DECIMAL(5,2) = NULL,
    @期末     DECIMAL(5,2) = NULL,
    @操作人   INT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @own BIT = CASE WHEN @@TRANCOUNT = 0 THEN 1 ELSE 0 END;
    IF @own = 1 BEGIN TRAN;
    BEGIN TRY
        DECLARE @工号 CHAR(8), @状态 VARCHAR(12), @总评 DECIMAL(5,2), @类型 VARCHAR(6), @录入工号 CHAR(8);
        SELECT @工号 = 工号 FROM dbo.账号 WHERE 账号号 = @操作人;

        IF NOT EXISTS (SELECT 1 FROM dbo.选课 WHERE 选课号 = @选课号 AND 教学班号 = @教学班号 AND 状态 = '已选')
            THROW 50000, N'NOT_FOUND|选课记录不存在或已退课', 1;

        IF @工号 IS NOT NULL AND EXISTS (SELECT 1 FROM dbo.教学班 WHERE 教学班号 = @教学班号 AND 主讲工号 = @工号)
        BEGIN
            SET @类型 = '教师'; SET @录入工号 = @工号;
        END
        ELSE IF EXISTS (SELECT 1 FROM dbo.助教任命 t
                        JOIN dbo.账号 a ON a.学号 = t.学号
                        WHERE t.教学班号 = @教学班号 AND a.账号号 = @操作人 AND t.状态 = '有效')
        BEGIN
            SET @类型 = '助教'; SET @录入工号 = NULL;
        END
        ELSE
            THROW 50000, N'AUTH_FORBIDDEN|只有主讲教师或本班助教可以录入成绩', 1;

        IF @平时 IS NULL OR @平时 NOT BETWEEN 0 AND 100
            THROW 50000, N'VALIDATION_ERROR|平时成绩必须在 0-100', 1;
        IF @期末 IS NULL OR @期末 NOT BETWEEN 0 AND 100
            THROW 50000, N'VALIDATION_ERROR|期末成绩必须在 0-100', 1;

        SET @总评 = dbo.fn_CalcTotal(@平时, @期末, CAST(0.40 AS DECIMAL(3,2)));

        SELECT @状态 = 状态 FROM dbo.成绩 WITH (UPDLOCK, HOLDLOCK) WHERE 选课号 = @选课号;
        IF @状态 IN ('待教师审核', '待教务审核', '已发布')
            THROW 50000, N'SCORE_LOCKED|成绩已提交审核或已发布，不能直接修改', 1;

        -- 未录入且总评非空表示已保存、待提交，沿用现有状态约束。
        IF @状态 IS NULL
        BEGIN
            INSERT dbo.成绩(选课号, 平时成绩, 期末成绩, 总评, 状态,
                            录入人类型, 录入人工号, 录入时间, 版本号)
            VALUES (@选课号, @平时, @期末, @总评, '未录入',
                    @类型, @录入工号, SYSDATETIME(), 1);
        END
        ELSE
        BEGIN
            UPDATE dbo.成绩
            SET 平时成绩 = @平时, 期末成绩 = @期末, 总评 = @总评,
                状态 = '未录入', 录入人类型 = @类型, 录入人工号 = @录入工号,
                录入时间 = SYSDATETIME(), 备注 = NULL
            WHERE 选课号 = @选课号;
        END

        IF @own = 1 COMMIT;
        SELECT @选课号 AS 选课号, @平时 AS 平时成绩, @期末 AS 期末成绩,
               @总评 AS 总评, '待提交' AS 状态,
               CAST(dbo.fn_ToGPA(@总评) AS DECIMAL(3,2)) AS 绩点;
    END TRY
    BEGIN CATCH
        IF @own = 1 AND @@TRANCOUNT > 0 ROLLBACK;
        THROW;
    END CATCH
END;
GO

CREATE OR ALTER PROCEDURE dbo.sp_SubmitScores
    @教学班号 INT,
    @操作人   INT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @own BIT = CASE WHEN @@TRANCOUNT = 0 THEN 1 ELSE 0 END;
    IF @own = 1 BEGIN TRAN;
    BEGIN TRY
        DECLARE @工号 CHAR(8);
        SELECT @工号 = 工号 FROM dbo.账号 WHERE 账号号 = @操作人;
        IF @工号 IS NULL OR NOT EXISTS (SELECT 1 FROM dbo.教学班 WHERE 教学班号 = @教学班号 AND 主讲工号 = @工号)
            THROW 50000, N'AUTH_FORBIDDEN|只有主讲教师可以提交成绩', 1;

        UPDATE g
        SET g.状态 = '待教师审核', g.版本号 = g.版本号 + 1
        FROM dbo.成绩 g
        JOIN dbo.选课 e ON e.选课号 = g.选课号
        WHERE e.教学班号 = @教学班号 AND e.状态 = '已选'
          AND g.状态 = '未录入' AND g.总评 IS NOT NULL
          AND g.平时成绩 IS NOT NULL AND g.期末成绩 IS NOT NULL;

        DECLARE @n INT = @@ROWCOUNT;
        IF @n = 0 THROW 50000, N'SCORE_BAD_STATE|暂无可提交的成绩，请先保存完整成绩', 1;
        IF @own = 1 COMMIT;
        SELECT @n AS 提交条数;
    END TRY
    BEGIN CATCH
        IF @own = 1 AND @@TRANCOUNT > 0 ROLLBACK;
        THROW;
    END CATCH
END;
GO

CREATE OR ALTER PROCEDURE dbo.sp_ReviewScoreTeacher
    @教学班号 INT,
    @通过     BIT,
    @意见     NVARCHAR(200) = NULL,
    @操作人   INT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @own BIT = CASE WHEN @@TRANCOUNT = 0 THEN 1 ELSE 0 END;
    IF @own = 1 BEGIN TRAN;
    BEGIN TRY
        DECLARE @工号 CHAR(8);
        SELECT @工号 = 工号 FROM dbo.账号 WHERE 账号号 = @操作人;
        IF @工号 IS NULL OR NOT EXISTS (SELECT 1 FROM dbo.教学班 WHERE 教学班号 = @教学班号 AND 主讲工号 = @工号)
            THROW 50000, N'AUTH_FORBIDDEN|只有主讲教师可以审核', 1;

        UPDATE g
        SET g.状态 = CASE WHEN @通过 = 1 THEN '待教务审核' ELSE '已退回' END,
            g.教师审核人工号 = @工号, g.教师审核时间 = SYSDATETIME(),
            g.备注 = LEFT(ISNULL(@意见, g.备注), 200),
            g.版本号 = g.版本号 + 1
        FROM dbo.成绩 g
        JOIN dbo.选课 e ON e.选课号 = g.选课号
        WHERE e.教学班号 = @教学班号 AND e.状态 = '已选' AND g.状态 = '待教师审核';

        DECLARE @n INT = @@ROWCOUNT;
        IF @n = 0 THROW 50000, N'SCORE_BAD_STATE|没有待教师审核的成绩', 1;
        IF @own = 1 COMMIT;
        SELECT @n AS 影响条数;
    END TRY
    BEGIN CATCH
        IF @own = 1 AND @@TRANCOUNT > 0 ROLLBACK;
        THROW;
    END CATCH
END;
GO

CREATE OR ALTER PROCEDURE dbo.sp_ReviewScoreAffairs
    @教学班号 INT,
    @通过     BIT,
    @意见     NVARCHAR(200) = NULL,
    @操作人   INT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @own BIT = CASE WHEN @@TRANCOUNT = 0 THEN 1 ELSE 0 END;
    IF @own = 1 BEGIN TRAN;
    BEGIN TRY
        DECLARE @工号 CHAR(8);
        SELECT @工号 = 工号 FROM dbo.账号 WHERE 账号号 = @操作人;

        UPDATE g
        SET g.状态 = CASE WHEN @通过 = 1 THEN '已发布' ELSE '已退回' END,
            g.教务审核人工号 = @工号, g.教务审核时间 = SYSDATETIME(),
            g.发布时间 = CASE WHEN @通过 = 1 THEN SYSDATETIME() ELSE g.发布时间 END,
            g.绩点 = CASE WHEN @通过 = 1 THEN dbo.fn_ToGPA(g.总评) ELSE g.绩点 END,
            g.备注 = LEFT(ISNULL(@意见, g.备注), 200),
            g.版本号 = g.版本号 + 1
        FROM dbo.成绩 g
        JOIN dbo.选课 e ON e.选课号 = g.选课号
        WHERE e.教学班号 = @教学班号 AND e.状态 = '已选' AND g.状态 = '待教务审核';

        DECLARE @n INT = @@ROWCOUNT;
        IF @n = 0 THROW 50000, N'SCORE_BAD_STATE|没有待教务审核的成绩', 1;
        IF @own = 1 COMMIT;
        SELECT @n AS 影响条数;
    END TRY
    BEGIN CATCH
        IF @own = 1 AND @@TRANCOUNT > 0 ROLLBACK;
        THROW;
    END CATCH
END;
GO

CREATE OR ALTER PROCEDURE dbo.sp_PublishScore
    @教学班号 INT,
    @操作人   INT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @own BIT = CASE WHEN @@TRANCOUNT = 0 THEN 1 ELSE 0 END;
    IF @own = 1 BEGIN TRAN;
    BEGIN TRY
        DECLARE @工号 CHAR(8);
        SELECT @工号 = 工号 FROM dbo.账号 WHERE 账号号 = @操作人;

        UPDATE g
        SET g.状态 = '已发布', g.发布时间 = SYSDATETIME(),
            g.教务审核人工号 = @工号, g.教务审核时间 = SYSDATETIME(),
            g.绩点 = dbo.fn_ToGPA(g.总评), g.版本号 = g.版本号 + 1
        FROM dbo.成绩 g
        JOIN dbo.选课 e ON e.选课号 = g.选课号
        WHERE e.教学班号 = @教学班号 AND e.状态 = '已选' AND g.状态 = '待教务审核';

        DECLARE @n INT = @@ROWCOUNT;
        IF @own = 1 COMMIT;
        SELECT @n AS 发布条数;
    END TRY
    BEGIN CATCH
        IF @own = 1 AND @@TRANCOUNT > 0 ROLLBACK;
        THROW;
    END CATCH
END;
GO

CREATE OR ALTER PROCEDURE dbo.sp_RequestScoreCorrection
    @选课号 BIGINT,
    @新分   DECIMAL(5,2),
    @理由   NVARCHAR(200),
    @操作人 INT,
    @审批号 BIGINT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @own BIT = CASE WHEN @@TRANCOUNT = 0 THEN 1 ELSE 0 END;
    IF @own = 1 BEGIN TRAN;
    BEGIN TRY
        IF @新分 < 0 OR @新分 > 100
            THROW 50000, N'VALIDATION_ERROR|总评必须在 0-100', 1;
        IF NOT EXISTS (SELECT 1 FROM dbo.成绩 WHERE 选课号 = @选课号 AND 状态 = '已发布')
            THROW 50000, N'SCORE_BAD_STATE|只有已发布成绩可以申请更正', 1;
        IF EXISTS (SELECT 1 FROM dbo.审批单
                   WHERE 业务类型 = '成绩更正'
                     AND 业务键 LIKE CONCAT(@选课号, ':%') AND 状态 = '待审批')
            THROW 50000, N'APPROVAL_DONE|该成绩已有待审批的更正申请', 1;

        INSERT dbo.审批单(业务类型, 业务键, 提交人账号, 状态, 当前节点, 摘要, 幂等键)
        VALUES ('成绩更正', CONCAT(@选课号, ':', @新分), @操作人, '待审批', '教务审批',
                LEFT(CONCAT(N'成绩更正：改为 ', @新分, N' 分；理由：', @理由), 200),
                CONCAT('corr-', @选课号, '-', @新分));
        SET @审批号 = SCOPE_IDENTITY();

        IF @own = 1 COMMIT;
        SELECT @审批号 AS 审批号;
    END TRY
    BEGIN CATCH
        IF @own = 1 AND @@TRANCOUNT > 0 ROLLBACK;
        THROW;
    END CATCH
END;
GO

CREATE OR ALTER PROCEDURE dbo.sp_AssignTA
    @教学班号 INT,
    @学号     CHAR(10),
    @操作人   INT,
    @职责     NVARCHAR(100) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @工号 CHAR(8), @主讲 CHAR(8);
    SELECT @工号 = 工号 FROM dbo.账号 WHERE 账号号 = @操作人;
    SELECT @主讲 = 主讲工号 FROM dbo.教学班 WHERE 教学班号 = @教学班号;

    IF @主讲 IS NULL THROW 50000, N'NOT_FOUND|教学班不存在或未指派教师', 1;
    IF @工号 IS NULL OR @工号 <> @主讲
        THROW 50000, N'AUTH_FORBIDDEN|只有主讲教师可以任命助教', 1;
    IF NOT EXISTS (SELECT 1 FROM dbo.学生 WHERE 学号 = @学号 AND 学籍状态 = '在读')
        THROW 50000, N'NOT_FOUND|学生不存在或不在读', 1;

    DECLARE @账号号 INT, @账号状态 VARCHAR(8);
    SELECT TOP (1) @账号号 = 账号号, @账号状态 = 状态
    FROM dbo.账号 WHERE 学号 = @学号;
    IF @账号号 IS NULL
        THROW 50000, N'VALIDATION_ERROR|该学生没有系统账号，无法任命助教', 1;
    IF @账号状态 <> N'正常'
        THROW 50000, N'VALIDATION_ERROR|该学生账号当前不可用，无法任命助教', 1;

    IF EXISTS (SELECT 1 FROM dbo.助教任命 WHERE 教学班号 = @教学班号 AND 学号 = @学号 AND 状态 = '有效')
        THROW 50000, N'VALIDATION_ERROR|该学生已是本班助教', 1;

    IF EXISTS (SELECT 1 FROM dbo.助教任命 WHERE 教学班号 = @教学班号 AND 学号 = @学号)
        UPDATE dbo.助教任命 SET 状态 = '有效', 任命人工号 = @工号,
               任命时间 = SYSDATETIME(), 职责 = @职责
        WHERE 教学班号 = @教学班号 AND 学号 = @学号;
    ELSE
        INSERT dbo.助教任命(教学班号, 学号, 任命人工号, 职责)
        VALUES (@教学班号, @学号, @工号, @职责);

    /* 任命助教即授予 ta 角色；若这是学生第一次获得该角色，强制会话失效，
       使其重新登录后按角色优先级进入助教视角。 */
    DECLARE @助教角色号 TINYINT = (SELECT 角色号 FROM dbo.角色 WHERE 角色码 = 'ta');
    IF @助教角色号 IS NULL
        THROW 50000, N'VALIDATION_ERROR|系统缺少助教角色', 1;
    IF NOT EXISTS (SELECT 1 FROM dbo.账号角色 WHERE 账号号 = @账号号 AND 角色号 = @助教角色号)
    BEGIN
        INSERT dbo.账号角色(账号号, 角色号, 范围类型, 范围值, 授予人账号)
        VALUES (@账号号, @助教角色号, 'SECTION', '0', @操作人);
        UPDATE dbo.账号 SET 会话版本 = 会话版本 + 1 WHERE 账号号 = @账号号;
    END
END;
GO
