/* 05_procedures/02_academic.sql — 开课申请、指派教师、审批推进 */
USE CourseMgr;
GO
SET NOCOUNT ON;
GO

CREATE OR ALTER PROCEDURE dbo.sp_OpenSection
    @教师工号   CHAR(8),
    @课程号     CHAR(8),
    @学期号     CHAR(11),
    @上课时间   VARCHAR(60),
    @上课地点   NVARCHAR(40),
    @容量       SMALLINT,
    @操作人账号 INT = NULL,
    @教学班号   INT OUTPUT,
    @审批号     BIGINT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @own BIT = CASE WHEN @@TRANCOUNT = 0 THEN 1 ELSE 0 END;
    IF @own = 1 BEGIN TRAN;
    BEGIN TRY
        IF NOT EXISTS (SELECT 1 FROM dbo.教师 WHERE 工号 = @教师工号)
            THROW 50000, N'NOT_FOUND|教师不存在', 1;
        IF NOT EXISTS (SELECT 1 FROM dbo.课程 WHERE 课程号 = @课程号 AND 是否开设 = 1)
            THROW 50000, N'NOT_FOUND|课程不存在或已停开', 1;
        IF NOT EXISTS (SELECT 1 FROM dbo.学期 WHERE 学期号 = @学期号)
            THROW 50000, N'NOT_FOUND|学期不存在', 1;
        IF NOT EXISTS (SELECT 1 FROM dbo.fn_SplitSlots(@上课时间))
            THROW 50000, N'VALIDATION_ERROR|上课时间格式应为 1:3-4;3:5-6', 1;
        IF @容量 < 1 OR @容量 > 300
            THROW 50000, N'VALIDATION_ERROR|容量必须在 1-300 之间', 1;

        IF @操作人账号 IS NULL
            SELECT TOP (1) @操作人账号 = 账号号 FROM dbo.账号 WHERE 工号 = @教师工号 AND 状态 = '正常';
        IF @操作人账号 IS NULL
            THROW 50000, N'AUTH_FORBIDDEN|教师没有可用账号', 1;

        DECLARE @班序 TINYINT = ISNULL((SELECT MAX(班序) FROM dbo.教学班
                                        WHERE 课程号 = @课程号 AND 学期号 = @学期号), 0) + 1;

        INSERT dbo.教学班(课程号, 学期号, 主讲工号, 班序, 上课时间, 上课地点, 容量, 状态)
        VALUES (@课程号, @学期号, @教师工号, @班序, @上课时间, @上课地点, @容量, '待审批');
        SET @教学班号 = SCOPE_IDENTITY();

        DECLARE @课程名 NVARCHAR(60) = (SELECT 课程名 FROM dbo.课程 WHERE 课程号 = @课程号);
        INSERT dbo.审批单(业务类型, 业务键, 学期号, 提交人账号, 状态, 当前节点, 摘要, 幂等键)
        VALUES ('开课', CAST(@教学班号 AS VARCHAR(20)), @学期号, @操作人账号, '待审批', '教务审批',
                LEFT(CONCAT(N'开课申请：', @课程名, N'（', @学期号, N'-', @班序, N'班，', @容量, N' 人）'), 200),
                CONCAT('open-', @教学班号));
        SET @审批号 = SCOPE_IDENTITY();

        IF @own = 1 COMMIT;
        SELECT @教学班号 AS 教学班号, @审批号 AS 审批号;
    END TRY
    BEGIN CATCH
        IF @own = 1 AND @@TRANCOUNT > 0 ROLLBACK;
        THROW;
    END CATCH
END;
GO

CREATE OR ALTER PROCEDURE dbo.sp_AssignTeacher
    @教学班号   INT,
    @教师工号   CHAR(8),
    @操作人账号 INT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    IF NOT EXISTS (SELECT 1 FROM dbo.教师 WHERE 工号 = @教师工号)
        THROW 50000, N'NOT_FOUND|教师不存在', 1;
    IF NOT EXISTS (SELECT 1 FROM dbo.教学班 WHERE 教学班号 = @教学班号)
        THROW 50000, N'NOT_FOUND|教学班不存在', 1;
    IF EXISTS (SELECT 1 FROM dbo.教学班 WHERE 教学班号 = @教学班号 AND 状态 = '已结课')
        THROW 50000, N'VALIDATION_ERROR|已结课教学班不能更换教师', 1;

    UPDATE dbo.教学班
    SET 主讲工号 = @教师工号, 更新时间 = SYSDATETIME()
    WHERE 教学班号 = @教学班号;
END;
GO

/* 通用审批：四眼原则 + 状态推进 + 业务副作用 */
CREATE OR ALTER PROCEDURE dbo.sp_Approve
    @审批号     BIGINT,
    @审批人账号 INT,
    @动作       VARCHAR(8),
    @意见       NVARCHAR(200) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @own BIT = CASE WHEN @@TRANCOUNT = 0 THEN 1 ELSE 0 END;
    IF @own = 1 BEGIN TRAN;
    BEGIN TRY
        DECLARE @业务类型 VARCHAR(12), @业务键 VARCHAR(40), @提交人 INT,
                @状态 VARCHAR(8), @节点 VARCHAR(12), @学期号 CHAR(11);
        SELECT @业务类型 = 业务类型, @业务键 = 业务键, @提交人 = 提交人账号,
               @状态 = 状态, @节点 = 当前节点, @学期号 = 学期号
        FROM dbo.审批单 WITH (UPDLOCK, HOLDLOCK)
        WHERE 审批号 = @审批号;

        IF @业务类型 IS NULL THROW 50000, N'NOT_FOUND|审批单不存在', 1;
        IF @状态 <> N'待审批' THROW 50000, N'APPROVAL_DONE|单据已处理', 1;
        IF @提交人 = @审批人账号 THROW 50000, N'APPROVAL_SELF|不能审批自己提交的单据', 1;
        IF @动作 NOT IN ('通过', '驳回') THROW 50000, N'VALIDATION_ERROR|动作只能是 通过/驳回', 1;

        INSERT dbo.审批记录(审批号, 节点, 审批人账号, 动作, 意见)
        VALUES (@审批号, @节点, @审批人账号, @动作, @意见);

        UPDATE dbo.审批单
        SET 状态 = CASE WHEN @动作 = '通过' THEN '已通过' ELSE '已驳回' END,
            当前节点 = '已完成', 完成时间 = SYSDATETIME()
        WHERE 审批号 = @审批号;

        IF @动作 = N'通过'
        BEGIN
            IF @业务类型 = N'开课'
                UPDATE dbo.教学班 SET 状态 = '可选', 更新时间 = SYSDATETIME()
                WHERE 教学班号 = TRY_CONVERT(INT, @业务键);

            ELSE IF @业务类型 = N'成绩发布'
                UPDATE g
                SET g.状态 = '已发布', g.发布时间 = SYSDATETIME(),
                    g.教务审核人工号 = (SELECT 工号 FROM dbo.账号 WHERE 账号号 = @审批人账号),
                    g.教务审核时间 = SYSDATETIME(),
                    g.绩点 = dbo.fn_ToGPA(g.总评), g.版本号 = g.版本号 + 1
                FROM dbo.成绩 g
                JOIN dbo.选课 e ON e.选课号 = g.选课号
                WHERE e.教学班号 = TRY_CONVERT(INT, @业务键)
                  AND e.状态 = '已选' AND g.状态 = '待教务审核';

            ELSE IF @业务类型 = N'特殊选课'
            BEGIN
                DECLARE @学号 CHAR(10) = LEFT(@业务键, CHARINDEX(':', @业务键) - 1);
                DECLARE @教学班号 INT = TRY_CONVERT(INT, SUBSTRING(@业务键, CHARINDEX(':', @业务键) + 1, 20));
                IF @学号 IS NULL OR @教学班号 IS NULL
                    THROW 50000, N'VALIDATION_ERROR|特殊选课业务键非法', 1;
                /* 特殊选课允许突破容量：把容量扩到 已选+1，再插入 */
                IF EXISTS (SELECT 1 FROM dbo.教学班 WHERE 教学班号 = @教学班号 AND 已选人数 >= 容量)
                    UPDATE dbo.教学班
                    SET 容量 = CASE WHEN 已选人数 + 1 <= 300 THEN 已选人数 + 1 ELSE 容量 END
                    WHERE 教学班号 = @教学班号 AND 已选人数 >= 容量;
                IF EXISTS (SELECT 1 FROM dbo.教学班 WHERE 教学班号 = @教学班号 AND 已选人数 >= 容量)
                    THROW 50000, N'ENROLL_FULL|容量已满且无法扩容', 1;
                IF EXISTS (SELECT 1 FROM dbo.选课 WHERE 学号 = @学号 AND 教学班号 = @教学班号 AND 状态 = '已选')
                    THROW 50000, N'ENROLL_DUP_COURSE|已选该教学班', 1;
                INSERT dbo.选课(学号, 教学班号, 选课来源, 状态)
                VALUES (@学号, @教学班号, '特殊', '已选');
            END

            ELSE IF @业务类型 = N'成绩更正'
            BEGIN
                DECLARE @选课号 BIGINT = TRY_CONVERT(BIGINT, LEFT(@业务键, CHARINDEX(':', @业务键) - 1));
                DECLARE @新分 DECIMAL(5,2) = TRY_CONVERT(DECIMAL(5,2), SUBSTRING(@业务键, CHARINDEX(':', @业务键) + 1, 10));
                IF @选课号 IS NULL OR @新分 IS NULL
                    THROW 50000, N'VALIDATION_ERROR|成绩更正业务键非法', 1;
                /* 已发布成绩由触发器拦截直接修改，这里用会话上下文显式放行本次更正 */
                EXEC sys.sp_set_session_context @key = N'allow_correction', @value = 1;
                UPDATE dbo.成绩
                SET 总评 = @新分, 绩点 = dbo.fn_ToGPA(@新分), 版本号 = 版本号 + 1,
                    备注 = LEFT(CONCAT(ISNULL(备注, N''), N' 更正为 ', @新分, N'（审批号 ', @审批号, N'）'), 200)
                WHERE 选课号 = @选课号;
                EXEC sys.sp_set_session_context @key = N'allow_correction', @value = NULL;
            END
        END
        ELSE
        BEGIN
            IF @业务类型 = N'开课'
                UPDATE dbo.教学班 SET 状态 = '已驳回', 更新时间 = SYSDATETIME()
                WHERE 教学班号 = TRY_CONVERT(INT, @业务键);
            ELSE IF @业务类型 = N'成绩发布'
                UPDATE g
                SET g.状态 = '已退回', g.教务审核人工号 = (SELECT 工号 FROM dbo.账号 WHERE 账号号 = @审批人账号),
                    g.教务审核时间 = SYSDATETIME(), g.版本号 = g.版本号 + 1
                FROM dbo.成绩 g
                JOIN dbo.选课 e ON e.选课号 = g.选课号
                WHERE e.教学班号 = TRY_CONVERT(INT, @业务键)
                  AND e.状态 = '已选' AND g.状态 = '待教务审核';
        END

        IF @own = 1 COMMIT;
        SELECT @审批号 AS 审批号,
               (SELECT 状态 FROM dbo.审批单 WHERE 审批号 = @审批号) AS 状态;
    END TRY
    BEGIN CATCH
        IF @own = 1 AND @@TRANCOUNT > 0 ROLLBACK;
        THROW;
    END CATCH
END;
GO
