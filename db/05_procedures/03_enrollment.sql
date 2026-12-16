/* 05_procedures/03_enrollment.sql — 选课、退课、特殊选课 */
USE CourseMgr;
GO
SET NOCOUNT ON;
GO

CREATE OR ALTER PROCEDURE dbo.sp_SelectCourse
    @学号     CHAR(10),
    @教学班号 INT,
    @操作人   INT = NULL,
    @选课号   BIGINT = NULL OUTPUT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @own BIT = CASE WHEN @@TRANCOUNT = 0 THEN 1 ELSE 0 END;
    IF @own = 1 BEGIN TRAN;
    BEGIN TRY
        /* 统一加锁顺序：先锁学生，再锁教学班。同一学生的并发选课在此串行化，
           避免两个不同教学班同时通过时间冲突检查；不同学生仍可并发选不同班。 */
        DECLARE @学生学号 CHAR(10);
        SELECT @学生学号 = 学号
        FROM dbo.学生 WITH (UPDLOCK, HOLDLOCK)
        WHERE 学号 = @学号 AND 学籍状态 = '在读';
        IF @学生学号 IS NULL
            THROW 50000, N'VALIDATION_ERROR|学生不存在或不在读', 1;

        DECLARE @容量 SMALLINT, @已选 SMALLINT, @状态 VARCHAR(8), @学期号 CHAR(11), @课程号 CHAR(8);
        SELECT @容量 = 容量, @已选 = 已选人数, @状态 = 状态, @学期号 = 学期号, @课程号 = 课程号
        FROM dbo.教学班 WITH (UPDLOCK, HOLDLOCK)
        WHERE 教学班号 = @教学班号;

        IF @状态 IS NULL THROW 50000, N'NOT_FOUND|教学班不存在', 1;
        IF @状态 <> N'可选' THROW 50000, N'ENROLL_NOT_OPEN|教学班未开放选课', 1;
        IF @已选 >= @容量 THROW 50000, N'ENROLL_FULL|容量已满', 1;
        IF NOT EXISTS (SELECT 1 FROM dbo.学期
                       WHERE 学期号 = @学期号
                         AND SYSDATETIME() BETWEEN 选课开始 AND 选课结束)
            THROW 50000, N'ENROLL_CLOSED|不在选课窗口', 1;
        IF EXISTS (SELECT 1 FROM dbo.选课 WHERE 学号 = @学号 AND 教学班号 = @教学班号 AND 状态 = '已选')
            THROW 50000, N'ENROLL_DUP_COURSE|已选该教学班', 1;
        IF dbo.fn_CheckTimeConflict(@学号, @教学班号) = 1
            THROW 50000, N'ENROLL_CONFLICT|上课时间冲突', 1;
        IF EXISTS (SELECT 1
                   FROM dbo.选课 e
                   JOIN dbo.教学班 s ON s.教学班号 = e.教学班号
                   JOIN dbo.课程 c1 ON c1.课程号 = s.课程号
                   JOIN dbo.课程 c2 ON c2.课程号 = @课程号
                   WHERE e.学号 = @学号 AND e.状态 = '已选'
                     AND s.学期号 = @学期号 AND c1.课程号 = c2.课程号)
            THROW 50000, N'ENROLL_DUP_COURSE|同一学期已选同一课程', 1;

        INSERT dbo.选课(学号, 教学班号, 选课来源, 状态)
        VALUES (@学号, @教学班号, '正常', '已选');
        SET @选课号 = SCOPE_IDENTITY();

        IF @own = 1 COMMIT;

        SELECT @选课号 AS 选课号, s.教学班号, s.课程号, c.课程名, t.姓名 AS 教师姓名,
               s.上课时间, s.上课地点, s.容量, s.已选人数
        FROM dbo.教学班 s
        JOIN dbo.课程 c ON c.课程号 = s.课程号
        LEFT JOIN dbo.教师 t ON t.工号 = s.主讲工号
        WHERE s.教学班号 = @教学班号;
    END TRY
    BEGIN CATCH
        IF @own = 1 AND @@TRANCOUNT > 0 ROLLBACK;
        THROW;
    END CATCH
END;
GO

CREATE OR ALTER PROCEDURE dbo.sp_DropCourse
    @学号    CHAR(10),
    @选课号  BIGINT,
    @操作人  INT = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @own BIT = CASE WHEN @@TRANCOUNT = 0 THEN 1 ELSE 0 END;
    IF @own = 1 BEGIN TRAN;
    BEGIN TRY
        DECLARE @学生学号 CHAR(10);
        SELECT @学生学号 = 学号 FROM dbo.学生 WITH (UPDLOCK, HOLDLOCK) WHERE 学号 = @学号;
        IF @学生学号 IS NULL THROW 50000, N'NOT_FOUND|学生不存在', 1;

        DECLARE @教学班号 INT, @状态 VARCHAR(8), @学期号 CHAR(11);
        SELECT @教学班号 = 教学班号, @状态 = 状态
        FROM dbo.选课 WITH (UPDLOCK, HOLDLOCK)
        WHERE 选课号 = @选课号 AND 学号 = @学号;

        IF @教学班号 IS NULL THROW 50000, N'NOT_FOUND|选课记录不存在', 1;
        IF @状态 <> N'已选' THROW 50000, N'VALIDATION_ERROR|该选课已退', 1;

        SELECT @学期号 = 学期号 FROM dbo.教学班 WHERE 教学班号 = @教学班号;
        IF NOT EXISTS (SELECT 1 FROM dbo.学期
                       WHERE 学期号 = @学期号 AND SYSDATETIME() BETWEEN 选课开始 AND 选课结束)
            THROW 50000, N'ENROLL_CLOSED|不在选课窗口', 1;
        IF EXISTS (SELECT 1 FROM dbo.成绩
                   WHERE 选课号 = @选课号 AND 状态 IN ('待教师审核', '待教务审核', '已发布'))
            THROW 50000, N'ENROLL_DROP_LOCKED|已有成绩不可退课', 1;

        UPDATE dbo.选课 SET 状态 = '已退', 退课时间 = SYSDATETIME() WHERE 选课号 = @选课号;
        IF @own = 1 COMMIT;
        SELECT @选课号 AS 选课号, '已退' AS 状态;
    END TRY
    BEGIN CATCH
        IF @own = 1 AND @@TRANCOUNT > 0 ROLLBACK;
        THROW;
    END CATCH
END;
GO

CREATE OR ALTER PROCEDURE dbo.sp_SpecialEnroll
    @学号     CHAR(10),
    @教学班号 INT,
    @理由     NVARCHAR(200),
    @操作人   INT,
    @审批号   BIGINT OUTPUT,
    @请求ID   VARCHAR(56) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @own BIT = CASE WHEN @@TRANCOUNT = 0 THEN 1 ELSE 0 END;
    IF @own = 1 BEGIN TRAN;
    BEGIN TRY
        /* 与选课/退课保持一致的加锁顺序：先学生，再教学班。 */
        DECLARE @学生学号 CHAR(10);
        SELECT @学生学号 = 学号 FROM dbo.学生 WITH (UPDLOCK, HOLDLOCK) WHERE 学号 = @学号;
        IF @学生学号 IS NULL THROW 50000, N'NOT_FOUND|学生不存在', 1;

        IF NOT EXISTS (SELECT 1 FROM dbo.教学班 WHERE 教学班号 = @教学班号)
            THROW 50000, N'NOT_FOUND|教学班不存在', 1;
        IF EXISTS (SELECT 1 FROM dbo.选课 WHERE 学号 = @学号 AND 教学班号 = @教学班号 AND 状态 = '已选')
            THROW 50000, N'ENROLL_DUP_COURSE|已选该教学班', 1;

        /* 每次新申请生成独立幂等键；如果调用方提供“同一次请求”的标识，
           重试同一标识时直接返回原审批单，不重复建单。
           固定业务键上的待办唯一索引继续阻止同一学生同一教学班重复待审批。 */
        DECLARE @幂等键 VARCHAR(64);
        IF @请求ID IS NULL OR LTRIM(RTRIM(@请求ID)) = N''
            SET @幂等键 = CONCAT('special-', @学号, '-', @教学班号, '-', CONVERT(VARCHAR(36), NEWID()));
        ELSE
            SET @幂等键 = CONCAT('special-', LEFT(LTRIM(RTRIM(@请求ID)), 56));

        DECLARE @现有审批号 BIGINT, @现有状态 VARCHAR(8);
        SELECT TOP (1) @现有审批号 = 审批号, @现有状态 = 状态
        FROM dbo.审批单
        WHERE 业务类型 = '特殊选课'
          AND 业务键 = CONCAT(@学号, ':', @教学班号)
          AND 幂等键 = @幂等键;
        IF @现有审批号 IS NOT NULL
        BEGIN
            SET @审批号 = @现有审批号;
            IF @own = 1 COMMIT;
            SELECT @审批号 AS 审批号, @现有状态 AS 状态;
            RETURN;
        END

        IF EXISTS (SELECT 1 FROM dbo.审批单
                   WHERE 业务类型 = '特殊选课'
                     AND 业务键 = CONCAT(@学号, ':', @教学班号) AND 状态 = '待审批')
            THROW 50000, N'APPROVAL_DONE|已有待审批的特殊选课申请', 1;

        INSERT dbo.审批单(业务类型, 业务键, 学期号, 提交人账号, 状态, 当前节点, 摘要, 幂等键)
        SELECT '特殊选课', CONCAT(@学号, ':', @教学班号), s.学期号, @操作人, '待审批', '教务审批',
               LEFT(CONCAT(N'特殊选课：', c.课程名, N'；理由：', @理由), 200),
               @幂等键
        FROM dbo.教学班 s JOIN dbo.课程 c ON c.课程号 = s.课程号
        WHERE s.教学班号 = @教学班号;
        SET @审批号 = SCOPE_IDENTITY();

        IF @own = 1 COMMIT;
        SELECT @审批号 AS 审批号, CAST(N'待审批' AS VARCHAR(8)) AS 状态;
    END TRY
    BEGIN CATCH
        IF @own = 1 AND @@TRANCOUNT > 0 ROLLBACK;
        THROW;
    END CATCH
END;
GO
