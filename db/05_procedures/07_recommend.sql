/* 05_procedures/07_recommend.sql — 可解释的混合推荐 */
USE CourseMgr;
GO
SET NOCOUNT ON;
GO

CREATE OR ALTER PROCEDURE dbo.sp_RecommendCourses
    @学号 CHAR(10),
    @数量 INT = 6
AS
BEGIN
    SET NOCOUNT ON;
    SET XACT_ABORT ON;
    IF @数量 < 1 OR @数量 > 20 SET @数量 = 6;

    DECLARE @专业号 CHAR(6), @年级 SMALLINT, @学院号 CHAR(4),
            @当前 CHAR(11) = dbo.fn_CurrentSemester();

    SELECT @专业号 = cl.专业号, @年级 = cl.年级, @学院号 = m.学院号
    FROM dbo.学生 st
    JOIN dbo.班级 cl ON cl.班号 = st.班号
    JOIN dbo.专业 m ON m.专业号 = cl.专业号
    WHERE st.学号 = @学号;

    IF @专业号 IS NULL
    BEGIN
        SELECT CAST(NULL AS CHAR(8)) AS 课程号, CAST(NULL AS NVARCHAR(60)) AS 课程名,
               CAST(NULL AS DECIMAL(3,1)) AS 学分, CAST(NULL AS VARCHAR(8)) AS 课程性质,
               CAST(NULL AS INT) AS 教学班号, CAST(NULL AS NVARCHAR(30)) AS 教师,
               CAST(NULL AS VARCHAR(60)) AS 上课时间, CAST(NULL AS NVARCHAR(40)) AS 上课地点,
               CAST(NULL AS DECIMAL(5,1)) AS 推荐分, CAST(NULL AS NVARCHAR(100)) AS 推荐理由
        WHERE 1 = 0;
        RETURN;
    END

    ;WITH 方案 AS (
        SELECT pc.课程号, pc.课程属性,
               ROW_NUMBER() OVER (PARTITION BY pc.课程号 ORDER BY p.版本 DESC) AS rn
        FROM dbo.培养方案 p
        JOIN dbo.培养方案课程 pc ON pc.方案号 = p.方案号
        WHERE p.专业号 = @专业号 AND p.入学年级 = @年级 AND p.状态 = '生效'
    ),
    同年级 AS (
        SELECT COUNT(*) AS 人数
        FROM dbo.学生 st2
        JOIN dbo.班级 cl2 ON cl2.班号 = st2.班号
        WHERE cl2.专业号 = @专业号 AND cl2.年级 = @年级
    ),
    协同 AS (
        SELECT s.课程号, COUNT(DISTINCT e.学号) AS 选课人数
        FROM dbo.选课 e
        JOIN dbo.教学班 s ON s.教学班号 = e.教学班号
        JOIN dbo.学生 st2 ON st2.学号 = e.学号
        JOIN dbo.班级 cl2 ON cl2.班号 = st2.班号
        WHERE e.状态 = '已选' AND cl2.专业号 = @专业号 AND cl2.年级 = @年级
        GROUP BY s.课程号
    ),
    热度 AS (
        SELECT s.课程号,
               CAST(SUM(CASE WHEN e.状态 = '已选' THEN 1 ELSE 0 END) AS DECIMAL(10,2))
                 / NULLIF(SUM(CAST(s.容量 AS DECIMAL(10,2))), 0) AS 比例
        FROM dbo.教学班 s
        LEFT JOIN dbo.选课 e ON e.教学班号 = s.教学班号
        WHERE s.学期号 IN (SELECT TOP (2) 学期号 FROM dbo.学期 ORDER BY 学期号 DESC)
        GROUP BY s.课程号
    ),
    候选 AS (
        SELECT c.课程号, c.课程名, c.学分, c.课程性质, c.开课学院号,
               sec.教学班号, sec.教师, sec.上课时间, sec.上课地点,
               CASE WHEN f.课程属性 = '必修' THEN 1.0
                    WHEN f.课程属性 = '选修' THEN 0.8 ELSE 0.0 END AS 方案分,
               CASE WHEN f.课程号 IS NOT NULL THEN 1 ELSE 0 END AS 在方案,
               CAST(CASE WHEN t.人数 = 0 THEN 0
                         WHEN ISNULL(x.选课人数, 0) >= t.人数 THEN 1
                         ELSE CAST(ISNULL(x.选课人数, 0) AS DECIMAL(5,2)) / t.人数 END AS DECIMAL(5,4)) AS 协同分,
               CAST(CASE WHEN c.开课学院号 = @学院号 THEN 0.5 ELSE 0 END
                    + CASE WHEN c.课程性质 = '选修' THEN 0.3 ELSE 0.15 END
                    + CASE WHEN ABS(c.学分 - 3) <= 1 THEN 0.2 ELSE 0 END AS DECIMAL(5,2)) AS 内容分,
               CAST(CASE WHEN ISNULL(h.比例, 0) > 1 THEN 1 ELSE ISNULL(h.比例, 0) END AS DECIMAL(5,4)) AS 热度分
        FROM dbo.课程 c
        CROSS JOIN 同年级 t
        OUTER APPLY (SELECT TOP (1) 课程属性, 课程号 FROM 方案 WHERE 方案.rn = 1 AND 方案.课程号 = c.课程号) f
        LEFT JOIN 协同 x ON x.课程号 = c.课程号
        LEFT JOIN 热度 h ON h.课程号 = c.课程号
        OUTER APPLY (
            SELECT TOP (1) s.教学班号, t2.姓名 AS 教师, s.上课时间, s.上课地点
            FROM dbo.教学班 s
            LEFT JOIN dbo.教师 t2 ON t2.工号 = s.主讲工号
            WHERE s.课程号 = c.课程号 AND s.学期号 = @当前
              AND s.状态 = '可选' AND s.已选人数 < s.容量
              AND dbo.fn_CheckTimeConflict(@学号, s.教学班号) = 0
            ORDER BY s.班序
        ) sec
        WHERE c.是否开设 = 1
          AND sec.教学班号 IS NOT NULL
          AND NOT EXISTS (
              SELECT 1 FROM dbo.选课 e
              JOIN dbo.教学班 s ON s.教学班号 = e.教学班号
              WHERE e.学号 = @学号 AND e.状态 = '已选' AND s.课程号 = c.课程号)
          AND NOT EXISTS (
              SELECT 1 FROM dbo.选课 e
              JOIN dbo.教学班 s ON s.教学班号 = e.教学班号
              JOIN dbo.成绩 g ON g.选课号 = e.选课号
              WHERE e.学号 = @学号 AND s.课程号 = c.课程号 AND g.状态 = '已发布')
    ),
    评分 AS (
        SELECT *,
               CAST(100 * (0.40 * 方案分 + 0.30 * 协同分 + 0.15 * 内容分 + 0.15 * 热度分) AS DECIMAL(5,1)) AS 推荐分
        FROM 候选
    ),
    排名 AS (
        SELECT *,
               ROW_NUMBER() OVER (PARTITION BY 开课学院号 ORDER BY 推荐分 DESC, 课程号) AS 学院序
        FROM 评分
    )
    SELECT TOP (@数量)
           课程号, 课程名, 学分, 课程性质, 教学班号, 教师, 上课时间, 上课地点,
           推荐分,
           CASE WHEN 在方案 = 1
                THEN CONCAT(N'培养方案', CASE WHEN 方案分 >= 1.0 THEN N'必修' ELSE N'选修' END, N'，尚未修读')
                ELSE N'同专业同学常选' END AS 推荐理由
    FROM 排名
    WHERE 学院序 <= 2
    ORDER BY 推荐分 DESC, 课程号;
END;
GO
