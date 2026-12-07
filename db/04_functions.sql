/* 04_functions.sql — 8 个函数 */
USE CourseMgr;
GO
SET NOCOUNT ON;
GO

/* 1. 拆分上课时间：1:3-4;3:5-6 -> 星期/起节/止节 */
CREATE OR ALTER FUNCTION dbo.fn_SplitSlots (@时间 VARCHAR(60))
RETURNS TABLE
AS
RETURN
(
    SELECT y.星期, y.起节, y.止节
    FROM (SELECT LTRIM(RTRIM(value)) AS seg FROM STRING_SPLIT(@时间, ';')) x
    CROSS APPLY (
        SELECT TRY_CONVERT(TINYINT, LEFT(x.seg, CHARINDEX(':', x.seg) - 1)) AS 星期,
               TRY_CONVERT(TINYINT, LEFT(SUBSTRING(x.seg, CHARINDEX(':', x.seg) + 1, 60),
                                         CHARINDEX('-', SUBSTRING(x.seg, CHARINDEX(':', x.seg) + 1, 60)) - 1)) AS 起节,
               TRY_CONVERT(TINYINT, SUBSTRING(SUBSTRING(x.seg, CHARINDEX(':', x.seg) + 1, 60),
                                              CHARINDEX('-', SUBSTRING(x.seg, CHARINDEX(':', x.seg) + 1, 60)) + 1, 10)) AS 止节
    ) y
    WHERE y.星期 BETWEEN 1 AND 7
      AND y.起节 BETWEEN 1 AND 14
      AND y.止节 BETWEEN y.起节 AND 14
);
GO

/* 2. 总评 */
CREATE OR ALTER FUNCTION dbo.fn_CalcTotal
(
    @平时 DECIMAL(5,2),
    @期末 DECIMAL(5,2),
    @权重 DECIMAL(3,2)
)
RETURNS DECIMAL(5,2)
AS
BEGIN
    IF @平时 IS NULL OR @期末 IS NULL RETURN NULL;
    RETURN CAST(ROUND(@平时 * @权重 + @期末 * (1 - @权重), 2) AS DECIMAL(5,2));
END;
GO

/* 3. 4.0 制绩点 */
CREATE OR ALTER FUNCTION dbo.fn_ToGPA (@总评 DECIMAL(5,2))
RETURNS DECIMAL(3,2)
AS
BEGIN
    IF @总评 IS NULL RETURN NULL;
    RETURN CASE
        WHEN @总评 >= 90 THEN 4.00
        WHEN @总评 >= 85 THEN 3.70
        WHEN @总评 >= 82 THEN 3.30
        WHEN @总评 >= 78 THEN 3.00
        WHEN @总评 >= 75 THEN 2.70
        WHEN @总评 >= 72 THEN 2.30
        WHEN @总评 >= 68 THEN 2.00
        WHEN @总评 >= 64 THEN 1.50
        WHEN @总评 >= 60 THEN 1.00
        ELSE 0.00
    END;
END;
GO

/* 4. 加权平均绩点，只算已发布 */
CREATE OR ALTER FUNCTION dbo.fn_StudentGPA
(
    @学号 CHAR(10),
    @学期号 CHAR(11) = NULL
)
RETURNS DECIMAL(3,2)
AS
BEGIN
    DECLARE @gpa DECIMAL(3,2);
    SELECT @gpa = CAST(SUM(g.绩点 * c.学分) / NULLIF(SUM(c.学分), 0) AS DECIMAL(3,2))
    FROM dbo.选课 e
    JOIN dbo.教学班 s ON s.教学班号 = e.教学班号
    JOIN dbo.课程 c ON c.课程号 = s.课程号
    JOIN dbo.成绩 g ON g.选课号 = e.选课号
    WHERE e.学号 = @学号
      AND g.状态 = '已发布'
      AND g.绩点 IS NOT NULL
      AND (@学期号 IS NULL OR s.学期号 = @学期号);
    RETURN ISNULL(@gpa, 0.00);
END;
GO

/* 5. 培养方案完成度 */
CREATE OR ALTER FUNCTION dbo.fn_PlanProgress (@学号 CHAR(10))
RETURNS TABLE
AS
RETURN
(
    SELECT 总学分,
           已修学分 AS 已修,
           在修学分 AS 在修,
           缺口学分 AS 缺口,
           完成率
    FROM dbo.vw_MyPlanProgress
    WHERE 学号 = @学号
);
GO

/* 6. 余量 */
CREATE OR ALTER FUNCTION dbo.fn_SectionSeats (@教学班号 INT)
RETURNS TABLE
AS
RETURN
(
    SELECT 教学班号, 容量, 已选人数,
           CAST(容量 - 已选人数 AS SMALLINT) AS 剩余
    FROM dbo.教学班
    WHERE 教学班号 = @教学班号
);
GO

/* 7. 时间冲突 */
CREATE OR ALTER FUNCTION dbo.fn_CheckTimeConflict
(
    @学号 CHAR(10),
    @教学班号 INT
)
RETURNS BIT
AS
BEGIN
    DECLARE @冲突 BIT = 0;
    ;WITH 目标 AS (
        SELECT s.星期, s.起节, s.止节
        FROM dbo.教学班 t
        CROSS APPLY dbo.fn_SplitSlots(t.上课时间) s
        WHERE t.教学班号 = @教学班号
    ),
    已选 AS (
        SELECT s.星期, s.起节, s.止节
        FROM dbo.选课 e
        JOIN dbo.教学班 t ON t.教学班号 = e.教学班号
        CROSS APPLY dbo.fn_SplitSlots(t.上课时间) s
        WHERE e.学号 = @学号 AND e.状态 = '已选'
    )
    SELECT @冲突 = CASE WHEN EXISTS (
        SELECT 1
        FROM 目标 a
        JOIN 已选 b ON a.星期 = b.星期 AND a.起节 <= b.止节 AND b.起节 <= a.止节
    ) THEN 1 ELSE 0 END;
    RETURN @冲突;
END;
GO

/* 8. 当前学期 */
CREATE OR ALTER FUNCTION dbo.fn_CurrentSemester ()
RETURNS CHAR(11)
AS
BEGIN
    RETURN (SELECT TOP (1) 学期号 FROM dbo.学期 WHERE 是否当前 = 1 ORDER BY 学期号 DESC);
END;
GO
