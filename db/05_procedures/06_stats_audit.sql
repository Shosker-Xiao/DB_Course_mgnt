/* 05_procedures/06_stats_audit.sql — 检索、统计、审计、导入 */
USE CourseMgr;
GO
SET NOCOUNT ON;
GO

CREATE OR ALTER PROCEDURE dbo.sp_SearchCourse
    @关键词 NVARCHAR(100) = NULL,
    @学院号 CHAR(4) = NULL,
    @性质   VARCHAR(8) = NULL,
    @学期号 CHAR(11) = NULL,
    @排序   VARCHAR(20) = 'default',
    @页     INT = 1,
    @页大小 INT = 20
AS
BEGIN
    SET NOCOUNT ON;
    IF @页 < 1 SET @页 = 1;
    IF @页大小 < 1 OR @页大小 > 100 SET @页大小 = 20;
    DECLARE @off INT = (@页 - 1) * @页大小;

    ;WITH 统计 AS (
        SELECT v.课程号,
               SUM(v.教学班数) AS 教学班数,
               SUM(v.选课人数) AS 选课人数,
               CAST(AVG(v.平均分) AS DECIMAL(5,2)) AS 平均分,
               CAST(AVG(v.及格率) AS DECIMAL(5,2)) AS 及格率
        FROM dbo.vw_CourseStats v
        WHERE @学期号 IS NULL OR v.学期号 = @学期号
        GROUP BY v.课程号
    ),
    结果 AS (
        SELECT c.课程号, c.课程名, c.学分, c.学时, c.课程性质,
               co.学院名 AS 开课学院, c.开课学院号,
               ISNULL(x.教学班数, 0) AS 教学班数,
               ISNULL(x.选课人数, 0) AS 选课人数,
               x.平均分, x.及格率
        FROM dbo.课程 c
        JOIN dbo.学院 co ON co.学院号 = c.开课学院号
        LEFT JOIN 统计 x ON x.课程号 = c.课程号
        WHERE c.是否开设 = 1
          AND (@学院号 IS NULL OR c.开课学院号 = @学院号)
          AND (@性质 IS NULL OR c.课程性质 = @性质)
          AND (@学期号 IS NULL OR EXISTS (SELECT 1 FROM dbo.教学班 s
                                          WHERE s.课程号 = c.课程号 AND s.学期号 = @学期号))
          AND (@关键词 IS NULL OR @关键词 = N'' OR c.课程名 LIKE N'%' + @关键词 + N'%'
               OR c.课程号 LIKE '%' + @关键词 + '%'
               OR EXISTS (SELECT 1 FROM dbo.教学班 s JOIN dbo.教师 t ON t.工号 = s.主讲工号
                          WHERE s.课程号 = c.课程号 AND t.姓名 LIKE N'%' + @关键词 + N'%'))
    )
    SELECT *
    FROM 结果
    ORDER BY
        CASE WHEN @排序 = 'credit_desc' THEN 学分 END DESC,
        CASE WHEN @排序 = 'credit_asc' THEN 学分 END ASC,
        CASE WHEN @排序 = 'name' THEN 课程名 END ASC,
        CASE WHEN @排序 = 'enroll_desc' THEN 选课人数 END DESC,
        CASE WHEN @排序 = 'score_desc' THEN 平均分 END DESC,
        课程号
    OFFSET @off ROWS FETCH NEXT @页大小 ROWS ONLY;

    SELECT COUNT(1) AS 总数
    FROM dbo.课程 c
    WHERE c.是否开设 = 1
      AND (@学院号 IS NULL OR c.开课学院号 = @学院号)
      AND (@性质 IS NULL OR c.课程性质 = @性质)
      AND (@学期号 IS NULL OR EXISTS (SELECT 1 FROM dbo.教学班 s
                                      WHERE s.课程号 = c.课程号 AND s.学期号 = @学期号))
      AND (@关键词 IS NULL OR @关键词 = N'' OR c.课程名 LIKE N'%' + @关键词 + N'%'
           OR c.课程号 LIKE '%' + @关键词 + '%'
           OR EXISTS (SELECT 1 FROM dbo.教学班 s JOIN dbo.教师 t ON t.工号 = s.主讲工号
                      WHERE s.课程号 = c.课程号 AND t.姓名 LIKE N'%' + @关键词 + N'%'));
END;
GO

CREATE OR ALTER PROCEDURE dbo.sp_StatsCourse
    @学期号 CHAR(11),
    @学院号 CHAR(4) = NULL
AS
BEGIN
    SET NOCOUNT ON;
    SELECT c.课程号, c.课程名, c.学分, c.课程性质, co.学院名 AS 开课学院,
           COUNT(DISTINCT s.教学班号) AS 教学班数,
           COUNT(DISTINCT e.选课号) AS 选课人数,
           CAST(AVG(CASE WHEN g.状态 = '已发布' THEN g.总评 END) AS DECIMAL(5,2)) AS 平均分,
           CAST(100.0 * SUM(CASE WHEN g.状态 = '已发布' AND g.总评 >= 60 THEN 1 ELSE 0 END)
                / NULLIF(COUNT(CASE WHEN g.状态 = '已发布' THEN 1 END), 0) AS DECIMAL(5,2)) AS 及格率
    FROM dbo.课程 c
    JOIN dbo.学院 co ON co.学院号 = c.开课学院号
    JOIN dbo.教学班 s ON s.课程号 = c.课程号 AND s.学期号 = @学期号
    LEFT JOIN dbo.选课 e ON e.教学班号 = s.教学班号 AND e.状态 = '已选'
    LEFT JOIN dbo.成绩 g ON g.选课号 = e.选课号
    WHERE @学院号 IS NULL OR c.开课学院号 = @学院号
    GROUP BY c.课程号, c.课程名, c.学分, c.课程性质, co.学院名
    ORDER BY 选课人数 DESC, c.课程号;

    SELECT CASE
             WHEN g.总评 < 60 THEN '不及格'
             WHEN g.总评 < 70 THEN '60-69'
             WHEN g.总评 < 80 THEN '70-79'
             WHEN g.总评 < 90 THEN '80-89'
             ELSE '90-100'
           END AS 分数段,
           COUNT(*) AS 人数
    FROM dbo.成绩 g
    JOIN dbo.选课 e ON e.选课号 = g.选课号
    JOIN dbo.教学班 s ON s.教学班号 = e.教学班号
    WHERE s.学期号 = @学期号 AND g.状态 = '已发布'
      AND (@学院号 IS NULL OR EXISTS (SELECT 1 FROM dbo.课程 c
                                      WHERE c.课程号 = s.课程号 AND c.开课学院号 = @学院号))
    GROUP BY CASE
               WHEN g.总评 < 60 THEN '不及格'
               WHEN g.总评 < 70 THEN '60-69'
               WHEN g.总评 < 80 THEN '70-79'
               WHEN g.总评 < 90 THEN '80-89'
               ELSE '90-100'
             END
    ORDER BY 分数段 DESC;
END;
GO

CREATE OR ALTER PROCEDURE dbo.sp_StatsCollege
    @学院号 CHAR(4) = NULL,
    @学期号 CHAR(11)
AS
BEGIN
    SET NOCOUNT ON;
    /* 学院 → 专业 → 班级 三级聚合 */
    SELECT '学院' AS 层级, co.学院号 AS 编号, co.学院名 AS 名称,
           COUNT(DISTINCT e.选课号) AS 选课人数,
           CAST(AVG(CASE WHEN g.状态 = '已发布' THEN g.总评 END) AS DECIMAL(5,2)) AS 平均分,
           CAST(100.0 * SUM(CASE WHEN g.状态 = '已发布' AND g.总评 >= 60 THEN 1 ELSE 0 END)
                / NULLIF(COUNT(CASE WHEN g.状态 = '已发布' THEN 1 END), 0) AS DECIMAL(5,2)) AS 及格率
    FROM dbo.学院 co
    JOIN dbo.专业 m ON m.学院号 = co.学院号
    JOIN dbo.班级 cl ON cl.专业号 = m.专业号
    JOIN dbo.学生 st ON st.班号 = cl.班号
    JOIN dbo.选课 e ON e.学号 = st.学号 AND e.状态 = '已选'
    JOIN dbo.教学班 s ON s.教学班号 = e.教学班号 AND s.学期号 = @学期号
    LEFT JOIN dbo.成绩 g ON g.选课号 = e.选课号
    WHERE @学院号 IS NULL OR co.学院号 = @学院号
    GROUP BY co.学院号, co.学院名

    UNION ALL

    SELECT '专业', m.专业号, m.专业名,
           COUNT(DISTINCT e.选课号),
           CAST(AVG(CASE WHEN g.状态 = '已发布' THEN g.总评 END) AS DECIMAL(5,2)),
           CAST(100.0 * SUM(CASE WHEN g.状态 = '已发布' AND g.总评 >= 60 THEN 1 ELSE 0 END)
                / NULLIF(COUNT(CASE WHEN g.状态 = '已发布' THEN 1 END), 0) AS DECIMAL(5,2))
    FROM dbo.专业 m
    JOIN dbo.学院 co ON co.学院号 = m.学院号
    JOIN dbo.班级 cl ON cl.专业号 = m.专业号
    JOIN dbo.学生 st ON st.班号 = cl.班号
    JOIN dbo.选课 e ON e.学号 = st.学号 AND e.状态 = '已选'
    JOIN dbo.教学班 s ON s.教学班号 = e.教学班号 AND s.学期号 = @学期号
    LEFT JOIN dbo.成绩 g ON g.选课号 = e.选课号
    WHERE @学院号 IS NULL OR co.学院号 = @学院号
    GROUP BY m.专业号, m.专业名

    UNION ALL

    SELECT '班级', cl.班号, cl.班名,
           COUNT(DISTINCT e.选课号),
           CAST(AVG(CASE WHEN g.状态 = '已发布' THEN g.总评 END) AS DECIMAL(5,2)),
           CAST(100.0 * SUM(CASE WHEN g.状态 = '已发布' AND g.总评 >= 60 THEN 1 ELSE 0 END)
                / NULLIF(COUNT(CASE WHEN g.状态 = '已发布' THEN 1 END), 0) AS DECIMAL(5,2))
    FROM dbo.班级 cl
    JOIN dbo.专业 m ON m.专业号 = cl.专业号
    JOIN dbo.学院 co ON co.学院号 = m.学院号
    JOIN dbo.学生 st ON st.班号 = cl.班号
    JOIN dbo.选课 e ON e.学号 = st.学号 AND e.状态 = '已选'
    JOIN dbo.教学班 s ON s.教学班号 = e.教学班号 AND s.学期号 = @学期号
    LEFT JOIN dbo.成绩 g ON g.选课号 = e.选课号
    WHERE @学院号 IS NULL OR co.学院号 = @学院号
    GROUP BY cl.班号, cl.班名
    ORDER BY 层级, 选课人数 DESC;
END;
GO

CREATE OR ALTER PROCEDURE dbo.sp_AuditQuery
    @账号号 INT = NULL,
    @模块   VARCHAR(20) = NULL,
    @动作   VARCHAR(30) = NULL,
    @开始   DATETIME2(0) = NULL,
    @结束   DATETIME2(0) = NULL,
    @结果   VARCHAR(4) = NULL,
    @页     INT = 1,
    @页大小 INT = 20
AS
BEGIN
    SET NOCOUNT ON;
    IF @页 < 1 SET @页 = 1;
    IF @页大小 < 1 OR @页大小 > 100 SET @页大小 = 20;
    DECLARE @off INT = (@页 - 1) * @页大小;

    SELECT 日志号, 账号号, 用户名, 姓名, 人员类型, 请求ID, 模块, 动作,
           目标表, 目标键, 变更前, 变更后, 时间, IP, 结果, 耗时毫秒
    FROM dbo.vw_AuditTrail
    WHERE (@账号号 IS NULL OR 账号号 = @账号号)
      AND (@模块 IS NULL OR 模块 = @模块)
      AND (@动作 IS NULL OR 动作 = @动作)
      AND (@结果 IS NULL OR 结果 = @结果)
      AND (@开始 IS NULL OR 时间 >= @开始)
      AND (@结束 IS NULL OR 时间 <= @结束)
    ORDER BY 时间 DESC, 日志号 DESC
    OFFSET @off ROWS FETCH NEXT @页大小 ROWS ONLY;

    SELECT COUNT(1) AS 总数
    FROM dbo.vw_AuditTrail
    WHERE (@账号号 IS NULL OR 账号号 = @账号号)
      AND (@模块 IS NULL OR 模块 = @模块)
      AND (@动作 IS NULL OR 动作 = @动作)
      AND (@结果 IS NULL OR 结果 = @结果)
      AND (@开始 IS NULL OR 时间 >= @开始)
      AND (@结束 IS NULL OR 时间 <= @结束);
END;
GO

/* 学生导入：JSON 行数组；逐行校验，有效行 upsert，错误行返回报告 */
CREATE OR ALTER PROCEDURE dbo.sp_ImportStudents
    @RowsJson NVARCHAR(MAX),
    @操作人   INT
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    DECLARE @own BIT = CASE WHEN @@TRANCOUNT = 0 THEN 1 ELSE 0 END;
    DECLARE @总 INT = 0, @成功 INT = 0, @失败 INT = 0, @更新 INT = 0;

    IF ISJSON(@RowsJson) = 0
        THROW 50000, N'VALIDATION_ERROR|导入数据不是合法 JSON', 1;

    CREATE TABLE #行
    (
        行号     INT,
        学号     CHAR(10)      COLLATE DATABASE_DEFAULT,
        姓名     NVARCHAR(30)  COLLATE DATABASE_DEFAULT,
        性别     NCHAR(1)       COLLATE DATABASE_DEFAULT,
        班号     CHAR(10)      COLLATE DATABASE_DEFAULT,
        入学年份 SMALLINT,
        手机     VARCHAR(20)   COLLATE DATABASE_DEFAULT,
        邮箱     VARCHAR(80)   COLLATE DATABASE_DEFAULT
    );
    INSERT #行 (行号, 学号, 姓名, 性别, 班号, 入学年份, 手机, 邮箱)
    SELECT 行号, 学号, 姓名, 性别, 班号, 入学年份, 手机, 邮箱
    FROM OPENJSON(@RowsJson)
    WITH (
        行号     INT           '$.row',
        学号     CHAR(10)      '$."学号"',
        姓名     NVARCHAR(30)  '$."姓名"',
        性别     NCHAR(1)       '$."性别"',
        班号     CHAR(10)      '$."班号"',
        入学年份 SMALLINT      '$."入学年份"',
        手机     VARCHAR(20)   '$."手机"',
        邮箱     VARCHAR(80)   '$."邮箱"'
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
    SELECT 行号, N'学号', ISNULL(学号, N''),
           CASE WHEN 学号 IS NULL OR LEN(LTRIM(RTRIM(学号))) <> 10 OR 学号 LIKE '%[^0-9]%'
                THEN N'学号必须为 10 位数字'
                WHEN EXISTS (SELECT 1 FROM #行 x WHERE x.学号 = #行.学号 AND x.行号 < #行.行号)
                THEN N'文件内学号重复'
           END
    FROM #行
    WHERE 学号 IS NULL OR LEN(LTRIM(RTRIM(学号))) <> 10 OR 学号 LIKE '%[^0-9]%'
       OR EXISTS (SELECT 1 FROM #行 x WHERE x.学号 = #行.学号 AND x.行号 < #行.行号);

    INSERT #错误 (行号, 列名, 值, 原因)
    SELECT 行号, N'姓名', ISNULL(姓名, N''), N'姓名不能为空'
    FROM #行 WHERE 姓名 IS NULL OR LTRIM(RTRIM(姓名)) = N'';

    INSERT #错误 (行号, 列名, 值, 原因)
    SELECT 行号, N'性别', ISNULL(性别, N''), N'性别只能是男/女'
    FROM #行 WHERE 性别 IS NULL OR 性别 NOT IN (N'男', N'女');

    INSERT #错误 (行号, 列名, 值, 原因)
    SELECT 行号, N'班号', ISNULL(班号, N''), N'班级不存在'
    FROM #行
    WHERE 班号 IS NULL OR NOT EXISTS (SELECT 1 FROM dbo.班级 c WHERE c.班号 = #行.班号);

    INSERT #错误 (行号, 列名, 值, 原因)
    SELECT 行号, N'入学年份', ISNULL(CAST(入学年份 AS NVARCHAR(10)), N''), N'入学年份不合法'
    FROM #行 WHERE 入学年份 IS NULL OR 入学年份 NOT BETWEEN 2000 AND 2100;

    IF @own = 1 BEGIN TRAN;
    BEGIN TRY
        UPDATE st
        SET 姓名 = r.姓名, 性别 = r.性别, 班号 = r.班号, 入学年份 = r.入学年份,
            手机 = r.手机, 邮箱 = r.邮箱
        FROM dbo.学生 st
        JOIN #行 r ON r.学号 = st.学号
        WHERE NOT EXISTS (SELECT 1 FROM #错误 er WHERE er.行号 = r.行号);
        SET @更新 = @@ROWCOUNT;

        INSERT dbo.学生(学号, 姓名, 性别, 班号, 入学年份, 手机, 邮箱)
        SELECT r.学号, r.姓名, r.性别, r.班号, r.入学年份, r.手机, r.邮箱
        FROM #行 r
        WHERE NOT EXISTS (SELECT 1 FROM #错误 er WHERE er.行号 = r.行号)
          AND NOT EXISTS (SELECT 1 FROM dbo.学生 st WHERE st.学号 = r.学号);
        SET @成功 = @@ROWCOUNT + @更新;
        SET @失败 = (SELECT COUNT(DISTINCT 行号) FROM #错误);

        IF @own = 1 COMMIT;

        SELECT @总 AS 总数, @成功 AS 成功数, @更新 AS 更新数, @失败 AS 失败数;
        SELECT 行号, 列名, 值, 原因 FROM #错误 ORDER BY 行号, 列名;
    END TRY
    BEGIN CATCH
        IF @own = 1 AND @@TRANCOUNT > 0 ROLLBACK;
        THROW;
    END CATCH
END;
GO
