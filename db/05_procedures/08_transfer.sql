/* 08_transfer.sql — 课程 XML 导入（行级校验 + upsert，模式同 sp_ImportStudents） */
USE CourseMgr;
GO
SET NOCOUNT ON;
GO

CREATE OR ALTER PROCEDURE dbo.sp_ImportCourses
    @CoursesJson NVARCHAR(MAX),
    @操作人      INT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @own BIT = CASE WHEN @@TRANCOUNT = 0 THEN 1 ELSE 0 END;
    DECLARE @总 INT = 0, @成功 INT = 0, @失败 INT = 0, @更新 INT = 0, @新增 INT = 0;

    IF ISJSON(@CoursesJson) = 0
        THROW 50000, N'VALIDATION_ERROR|导入数据不是合法 JSON', 1;

    CREATE TABLE #行
    (
        行号       INT,
        课程号     CHAR(8)      COLLATE DATABASE_DEFAULT,
        课程名     NVARCHAR(60) COLLATE DATABASE_DEFAULT,
        学分       DECIMAL(3,1),
        学时       SMALLINT,
        课程性质   VARCHAR(8)   COLLATE DATABASE_DEFAULT,
        开课学院号 CHAR(4)      COLLATE DATABASE_DEFAULT
    );
    INSERT #行 (行号, 课程号, 课程名, 学分, 学时, 课程性质, 开课学院号)
    SELECT 行号, 课程号, 课程名, 学分, 学时, 课程性质, 开课学院号
    FROM OPENJSON(@CoursesJson)
    WITH (
        行号       INT          '$.row',
        课程号     CHAR(8)      '$."课程号"',
        课程名     NVARCHAR(60) '$."课程名"',
        学分       DECIMAL(3,1) '$."学分"',
        学时       SMALLINT     '$."学时"',
        课程性质   VARCHAR(8)   '$."课程性质"',
        开课学院号 CHAR(4)      '$."开课学院号"'
    );
    SET @总 = @@ROWCOUNT;

    CREATE TABLE #错误
    (
        行号 INT,
        列名 NVARCHAR(30)  COLLATE DATABASE_DEFAULT,
        值   NVARCHAR(100) COLLATE DATABASE_DEFAULT,
        原因 NVARCHAR(200) COLLATE DATABASE_DEFAULT
    );

    INSERT #错误 (行号, 列名, 值, 原因)
    SELECT 行号, N'课程号', ISNULL(课程号, N''),
           CASE WHEN 课程号 IS NULL OR LEN(LTRIM(RTRIM(课程号))) <> 8
                THEN N'课程号必须为 8 位'
                WHEN EXISTS (SELECT 1 FROM #行 x WHERE x.课程号 = #行.课程号 AND x.行号 < #行.行号)
                THEN N'文件内课程号重复'
           END
    FROM #行
    WHERE 课程号 IS NULL OR LEN(LTRIM(RTRIM(课程号))) <> 8
       OR EXISTS (SELECT 1 FROM #行 x WHERE x.课程号 = #行.课程号 AND x.行号 < #行.行号);

    INSERT #错误 (行号, 列名, 值, 原因)
    SELECT 行号, N'课程名', ISNULL(课程名, N''), N'课程名不能为空'
    FROM #行 WHERE 课程名 IS NULL OR LTRIM(RTRIM(课程名)) = N'';

    INSERT #错误 (行号, 列名, 值, 原因)
    SELECT 行号, N'学分', ISNULL(CAST(学分 AS NVARCHAR(10)), N''), N'学分必须在 0.5-10 之间'
    FROM #行 WHERE 学分 IS NULL OR 学分 < 0.5 OR 学分 > 10;

    INSERT #错误 (行号, 列名, 值, 原因)
    SELECT 行号, N'学时', ISNULL(CAST(学时 AS NVARCHAR(10)), N''), N'学时必须在 8-200 之间'
    FROM #行 WHERE 学时 IS NULL OR 学时 < 8 OR 学时 > 200;

    INSERT #错误 (行号, 列名, 值, 原因)
    SELECT 行号, N'课程性质', ISNULL(课程性质, N''), N'课程性质只能是必修/选修/通识'
    FROM #行 WHERE 课程性质 IS NULL OR 课程性质 NOT IN (N'必修', N'选修', N'通识');

    INSERT #错误 (行号, 列名, 值, 原因)
    SELECT 行号, N'开课学院号', ISNULL(开课学院号, N''), N'学院不存在'
    FROM #行
    WHERE 开课学院号 IS NULL OR NOT EXISTS (SELECT 1 FROM dbo.学院 c WHERE c.学院号 = #行.开课学院号);

    IF @own = 1 BEGIN TRAN;
    BEGIN TRY
        UPDATE c
        SET 课程名 = r.课程名, 学分 = r.学分, 学时 = r.学时,
            课程性质 = r.课程性质, 开课学院号 = r.开课学院号
        FROM dbo.课程 c
        JOIN #行 r ON r.课程号 = c.课程号
        WHERE NOT EXISTS (SELECT 1 FROM #错误 e WHERE e.行号 = r.行号);
        SET @更新 = @@ROWCOUNT;

        INSERT dbo.课程(课程号, 课程名, 学分, 学时, 课程性质, 开课学院号)
        SELECT r.课程号, r.课程名, r.学分, r.学时, r.课程性质, r.开课学院号
        FROM #行 r
        WHERE NOT EXISTS (SELECT 1 FROM #错误 e WHERE e.行号 = r.行号)
          AND NOT EXISTS (SELECT 1 FROM dbo.课程 c WHERE c.课程号 = r.课程号);
        SET @新增 = @@ROWCOUNT;
        SET @成功 = @新增 + @更新;
        SET @失败 = (SELECT COUNT(DISTINCT 行号) FROM #错误);

        IF @own = 1 COMMIT;
    END TRY
    BEGIN CATCH
        IF @own = 1 AND @@TRANCOUNT > 0 ROLLBACK;
        THROW;
    END CATCH;

    /* 导入动作留痕（触发器与 HTTP 审计之外的数据库侧审计）。
       导入已提交，审计写入失败不应把成功结果改判为失败。 */
    BEGIN TRY
        INSERT dbo.操作日志(账号号, 模块, 动作, 目标表, 变更后, 结果, 耗时毫秒)
        VALUES (@操作人, N'transfer', N'import_courses', N'课程',
                N'总数=' + CAST(@总 AS NVARCHAR(10)) + N';新增=' + CAST(@新增 AS NVARCHAR(10))
                + N';更新=' + CAST(@更新 AS NVARCHAR(10)) + N';失败=' + CAST(@失败 AS NVARCHAR(10)),
                N'成功', 0);
    END TRY
    BEGIN CATCH
        /* 忽略审计写入异常，保留导入结果 */
    END CATCH;

    SELECT 总数 = @总, 成功数 = @成功, 更新数 = @更新, 失败数 = @失败, 新增数 = @新增;
    SELECT 行号, 列名, 值, 原因 FROM #错误 ORDER BY 行号;
END
GO

/* 记录脚本版本 */
MERGE dbo.SchemaVersion AS t
USING (SELECT 9 AS 版本号, N'05_procedures/08_transfer.sql' AS 脚本名) AS s
ON t.版本号 = s.版本号
WHEN NOT MATCHED THEN INSERT (版本号, 脚本名) VALUES (s.版本号, s.脚本名);
GO
