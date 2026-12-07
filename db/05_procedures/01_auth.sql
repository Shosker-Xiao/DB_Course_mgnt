/* 05_procedures/01_auth.sql — 认证：登录、登录结果、登出、改密、注册 */
USE CourseMgr;
GO
SET NOCOUNT ON;
GO

/* 登录第一步：取账号与状态，不校验哈希（argon2 在应用层） */
CREATE OR ALTER PROCEDURE dbo.sp_Login
    @用户名 VARCHAR(40),
    @IP     VARCHAR(45) = NULL,
    @UA     VARCHAR(200) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @账号号 INT, @状态 VARCHAR(8), @锁定至 DATETIME2(0), @失败次数 TINYINT;

    SELECT @账号号 = 账号号, @状态 = 状态, @锁定至 = 锁定至, @失败次数 = 失败次数
    FROM dbo.账号 WITH (UPDLOCK, HOLDLOCK)
    WHERE 用户名 = @用户名;

    IF @账号号 IS NULL
    BEGIN
        INSERT dbo.登录日志(用户名, IP, UA, 结果, 原因)
        VALUES (@用户名, @IP, @UA, '失败', '用户不存在');
        THROW 50000, N'AUTH_BAD_CREDENTIAL|用户名或密码错误', 1;
    END

    /* 锁定期已过则自动解锁 */
    IF @锁定至 IS NOT NULL AND @锁定至 <= SYSDATETIME()
    BEGIN
        UPDATE dbo.账号 SET 失败次数 = 0, 锁定至 = NULL,
               状态 = CASE WHEN 状态 = '锁定' THEN '正常' ELSE 状态 END
        WHERE 账号号 = @账号号;
        SET @锁定至 = NULL;
    END

    IF @锁定至 IS NOT NULL AND @锁定至 > SYSDATETIME()
    BEGIN
        INSERT dbo.登录日志(账号号, 用户名, IP, UA, 结果, 原因)
        VALUES (@账号号, @用户名, @IP, @UA, '失败', '账号锁定');
        THROW 50000, N'AUTH_LOCKED|账号已锁定，请稍后再试', 1;
    END

    IF @状态 = N'待审核'
    BEGIN
        INSERT dbo.登录日志(账号号, 用户名, IP, UA, 结果, 原因)
        VALUES (@账号号, @用户名, @IP, @UA, '失败', '待审核');
        THROW 50000, N'AUTH_PENDING|账号待教务审核', 1;
    END
    IF @状态 = N'停用'
    BEGIN
        INSERT dbo.登录日志(账号号, 用户名, IP, UA, 结果, 原因)
        VALUES (@账号号, @用户名, @IP, @UA, '失败', '已停用');
        THROW 50000, N'AUTH_FORBIDDEN|账号已停用', 1;
    END

    SELECT 账号号, 用户名, 密码哈希, 哈希参数, 人员类型, 学号, 工号, 教务号,
           状态, 失败次数, 锁定至, 会话版本, 密码更新时间
    FROM dbo.账号
    WHERE 账号号 = @账号号;
END;
GO

/* 登录第二步：成功清计数、失败累加并可能锁定，同时写登录日志 */
CREATE OR ALTER PROCEDURE dbo.sp_LoginResult
    @账号号 INT,
    @成功   BIT,
    @IP     VARCHAR(45) = NULL,
    @UA     VARCHAR(200) = NULL,
    @原因   VARCHAR(40) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @用户名 VARCHAR(40), @失败次数 TINYINT, @上限 TINYINT = 5, @锁分钟 TINYINT = 15;

    SELECT @用户名 = 用户名, @失败次数 = 失败次数 FROM dbo.账号 WHERE 账号号 = @账号号;
    IF @用户名 IS NULL RETURN;

    IF @成功 = 1
    BEGIN
        UPDATE dbo.账号 SET 失败次数 = 0, 锁定至 = NULL, 上次登录 = SYSDATETIME(),
               状态 = CASE WHEN 状态 = '锁定' THEN '正常' ELSE 状态 END
        WHERE 账号号 = @账号号;
        INSERT dbo.登录日志(账号号, 用户名, IP, UA, 结果, 原因)
        VALUES (@账号号, @用户名, @IP, @UA, '成功', ISNULL(@原因, '登录成功'));
    END
    ELSE
    BEGIN
        SET @失败次数 = @失败次数 + 1;
        UPDATE dbo.账号
        SET 失败次数 = @失败次数,
            锁定至 = CASE WHEN @失败次数 >= @上限 THEN DATEADD(MINUTE, @锁分钟, SYSDATETIME()) ELSE 锁定至 END,
            状态 = CASE WHEN @失败次数 >= @上限 THEN '锁定' ELSE 状态 END
        WHERE 账号号 = @账号号;
        INSERT dbo.登录日志(账号号, 用户名, IP, UA, 结果, 原因)
        VALUES (@账号号, @用户名, @IP, @UA, '失败', ISNULL(@原因, '密码错误'));
    END
END;
GO

CREATE OR ALTER PROCEDURE dbo.sp_Logout
    @账号号 INT,
    @IP     VARCHAR(45) = NULL,
    @UA     VARCHAR(200) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    DECLARE @用户名 VARCHAR(40);
    SELECT @用户名 = 用户名 FROM dbo.账号 WHERE 账号号 = @账号号;
    IF @用户名 IS NOT NULL
        INSERT dbo.登录日志(账号号, 用户名, IP, UA, 结果, 原因)
        VALUES (@账号号, @用户名, @IP, @UA, '成功', '登出');
END;
GO

CREATE OR ALTER PROCEDURE dbo.sp_ChangePassword
    @账号号     INT,
    @新哈希     VARCHAR(255),
    @哈希参数   VARCHAR(60) = 'argon2id'
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    IF NOT EXISTS (SELECT 1 FROM dbo.账号 WHERE 账号号 = @账号号)
        THROW 50000, N'AUTH_INVALID|账号不存在', 1;

    UPDATE dbo.账号
    SET 密码哈希 = @新哈希, 哈希参数 = @哈希参数,
        密码更新时间 = SYSDATETIME(), 会话版本 = 会话版本 + 1,
        失败次数 = 0, 锁定至 = NULL,
        状态 = CASE WHEN 状态 = '锁定' THEN '正常' ELSE 状态 END
    WHERE 账号号 = @账号号;
END;
GO

CREATE OR ALTER PROCEDURE dbo.sp_RegisterStudent
    @学号   CHAR(10),
    @姓名   NVARCHAR(30),
    @用户名 VARCHAR(40),
    @哈希   VARCHAR(255),
    @账号号 INT OUTPUT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @own BIT = CASE WHEN @@TRANCOUNT = 0 THEN 1 ELSE 0 END;
    IF @own = 1 BEGIN TRAN;

    BEGIN TRY
        IF NOT EXISTS (SELECT 1 FROM dbo.学生 WHERE 学号 = @学号 AND 姓名 = @姓名)
            THROW 50000, N'AUTH_BAD_CREDENTIAL|学号与姓名不匹配', 1;
        IF EXISTS (SELECT 1 FROM dbo.账号 WHERE 学号 = @学号)
            THROW 50000, N'IMPORT_DUPLICATE|该学号已注册账号', 1;
        IF EXISTS (SELECT 1 FROM dbo.账号 WHERE 用户名 = @用户名)
            THROW 50000, N'IMPORT_DUPLICATE|用户名已被占用', 1;

        INSERT dbo.账号(用户名, 密码哈希, 哈希参数, 人员类型, 学号, 状态, 密码更新时间)
        VALUES (@用户名, @哈希, 'argon2id', '学生', @学号, '待审核', SYSDATETIME());
        SET @账号号 = SCOPE_IDENTITY();

        INSERT dbo.账号角色(账号号, 角色号, 范围类型, 范围值)
        SELECT @账号号, 角色号, 'SELF', @学号 FROM dbo.角色 WHERE 角色码 = 'student';

        IF @own = 1 COMMIT;
    END TRY
    BEGIN CATCH
        IF @own = 1 AND @@TRANCOUNT > 0 ROLLBACK;
        THROW;
    END CATCH
END;
GO
