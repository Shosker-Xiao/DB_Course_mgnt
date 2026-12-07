/* 03_views.sql — 8 个外模式视图（列裁剪 / 掩码） */
USE CourseMgr;
GO
SET NOCOUNT ON;
GO

/* 1. 学生课表 */
CREATE OR ALTER VIEW dbo.vw_StudentSchedule
AS
SELECT e.学号,
       s.学期号,
       s.教学班号,
       s.课程号,
       c.课程名,
       c.学分,
       c.课程性质,
       t.姓名 AS 教师姓名,
       s.上课时间,
       s.上课地点,
       e.选课号,
       e.选课时间
FROM dbo.选课 e
JOIN dbo.教学班 s ON s.教学班号 = e.教学班号
JOIN dbo.课程 c ON c.课程号 = s.课程号
LEFT JOIN dbo.教师 t ON t.工号 = s.主讲工号
WHERE e.状态 = '已选';
GO

/* 2. 学生成绩单：只暴露已发布成绩 */
CREATE OR ALTER VIEW dbo.vw_StudentTranscript
AS
SELECT e.学号,
       s.学期号,
       s.课程号,
       c.课程名,
       c.学分,
       c.课程性质,
       t.姓名 AS 教师姓名,
       g.总评,
       g.绩点,
       g.发布时间,
       e.选课号
FROM dbo.选课 e
JOIN dbo.教学班 s ON s.教学班号 = e.教学班号
JOIN dbo.课程 c ON c.课程号 = s.课程号
JOIN dbo.成绩 g ON g.选课号 = e.选课号
LEFT JOIN dbo.教师 t ON t.工号 = s.主讲工号
WHERE g.状态 = '已发布';
GO

/* 3. 教师任教班名单：手机/邮箱掩码 */
CREATE OR ALTER VIEW dbo.vw_TeacherSectionRoster
AS
SELECT s.教学班号,
       e.选课号,
       st.学号,
       st.姓名,
       st.班号,
       st.性别,
       CASE WHEN st.手机 IS NULL THEN NULL
            ELSE LEFT(st.手机, 3) + '****' + RIGHT(st.手机, 4) END AS 手机,
       CASE WHEN st.邮箱 IS NULL THEN NULL
            WHEN CHARINDEX('@', st.邮箱) <= 1 THEN '***'
            ELSE LEFT(st.邮箱, 2) + '***' + SUBSTRING(st.邮箱, CHARINDEX('@', st.邮箱), 80) END AS 邮箱,
       e.状态 AS 选课状态,
       e.选课时间
FROM dbo.选课 e
JOIN dbo.教学班 s ON s.教学班号 = e.教学班号
JOIN dbo.学生 st ON st.学号 = e.学号
WHERE e.状态 = '已选';
GO

/* 4. 助教名单：更严格，只有身份与选课状态 */
CREATE OR ALTER VIEW dbo.vw_TASectionRoster
AS
SELECT s.教学班号,
       e.选课号,
       st.学号,
       st.姓名,
       st.班号,
       e.状态 AS 选课状态
FROM dbo.选课 e
JOIN dbo.教学班 s ON s.教学班号 = e.教学班号
JOIN dbo.学生 st ON st.学号 = e.学号
WHERE e.状态 = '已选';
GO

/* 5. 待办审批 */
CREATE OR ALTER VIEW dbo.vw_PendingApprovals
AS
SELECT a.审批号,
       a.业务类型,
       a.业务键,
       a.学期号,
       a.提交人账号,
       ISNULL(p.姓名, acc.用户名) AS 提交人,
       a.提交时间,
       a.状态,
       a.当前节点,
       a.摘要
FROM dbo.审批单 a
JOIN dbo.账号 acc ON acc.账号号 = a.提交人账号
LEFT JOIN dbo.学生 p1 ON p1.学号 = acc.学号
LEFT JOIN dbo.教师 p2 ON p2.工号 = acc.工号
LEFT JOIN dbo.教务人员 p3 ON p3.教务号 = acc.教务号
CROSS APPLY (SELECT COALESCE(p1.姓名, p2.姓名, p3.姓名) AS 姓名) p
WHERE a.状态 = '待审批';
GO

/* 6. 课程维度统计 */
CREATE OR ALTER VIEW dbo.vw_CourseStats
AS
SELECT c.课程号,
       c.课程名,
       c.学分,
       c.课程性质,
       co.学院名 AS 开课学院,
       s.学期号,
       COUNT(DISTINCT s.教学班号) AS 教学班数,
       COUNT(DISTINCT CASE WHEN e.状态 = '已选' THEN e.选课号 END) AS 选课人数,
       CAST(AVG(CASE WHEN g.状态 = '已发布' THEN g.总评 END) AS DECIMAL(5,2)) AS 平均分,
       CAST(100.0 * SUM(CASE WHEN g.状态 = '已发布' AND g.总评 >= 60 THEN 1 ELSE 0 END)
            / NULLIF(COUNT(CASE WHEN g.状态 = '已发布' THEN 1 END), 0) AS DECIMAL(5,2)) AS 及格率
FROM dbo.课程 c
JOIN dbo.学院 co ON co.学院号 = c.开课学院号
JOIN dbo.教学班 s ON s.课程号 = c.课程号
LEFT JOIN dbo.选课 e ON e.教学班号 = s.教学班号
LEFT JOIN dbo.成绩 g ON g.选课号 = e.选课号 AND e.状态 = '已选'
GROUP BY c.课程号, c.课程名, c.学分, c.课程性质, co.学院名, s.学期号;
GO

/* 7. 培养方案完成度（按学生逐行展开，应用层用 学号 过滤） */
CREATE OR ALTER VIEW dbo.vw_MyPlanProgress
AS
SELECT st.学号,
       p.方案号,
       p.专业号,
       p.入学年级,
       p.版本,
       p.总学分,
       ISNULL(pc.已修学分, 0) AS 已修学分,
       ISNULL(ec.在修学分, 0) AS 在修学分,
       CAST(CASE WHEN p.总学分 = 0 THEN 0
                 ELSE CASE WHEN p.总学分 - ISNULL(pc.已修学分, 0) - ISNULL(ec.在修学分, 0) < 0 THEN 0
                           ELSE p.总学分 - ISNULL(pc.已修学分, 0) - ISNULL(ec.在修学分, 0) END
            END AS DECIMAL(4,1)) AS 缺口学分,
       CAST(CASE WHEN p.总学分 = 0 THEN 0
                 ELSE 100.0 * ISNULL(pc.已修学分, 0) / p.总学分 END AS DECIMAL(5,2)) AS 完成率
FROM dbo.学生 st
JOIN dbo.班级 cl ON cl.班号 = st.班号
OUTER APPLY (
    SELECT TOP (1) x.方案号, x.专业号, x.入学年级, x.版本, x.总学分
    FROM dbo.培养方案 x
    WHERE x.专业号 = cl.专业号 AND x.入学年级 = cl.年级 AND x.状态 = '生效'
    ORDER BY x.版本 DESC
) p
OUTER APPLY (
    SELECT SUM(pc2.学分) AS 已修学分
    FROM dbo.培养方案课程 pc2
    WHERE pc2.方案号 = p.方案号
      AND EXISTS (SELECT 1 FROM dbo.选课 e2
                  JOIN dbo.教学班 s2 ON s2.教学班号 = e2.教学班号
                  JOIN dbo.成绩 g2 ON g2.选课号 = e2.选课号
                  WHERE e2.学号 = st.学号 AND s2.课程号 = pc2.课程号
                    AND g2.状态 = '已发布' AND g2.总评 >= 60)
) pc
OUTER APPLY (
    SELECT SUM(pc3.学分) AS 在修学分
    FROM dbo.培养方案课程 pc3
    WHERE pc3.方案号 = p.方案号
      AND EXISTS (SELECT 1 FROM dbo.选课 e3
                  JOIN dbo.教学班 s3 ON s3.教学班号 = e3.教学班号
                  LEFT JOIN dbo.成绩 g3 ON g3.选课号 = e3.选课号
                  WHERE e3.学号 = st.学号 AND s3.课程号 = pc3.课程号
                    AND e3.状态 = '已选' AND (g3.状态 IS NULL OR g3.状态 <> '已发布'))
) ec
WHERE p.方案号 IS NOT NULL;
GO

/* 8. 操作日志 + 人员姓名 */
CREATE OR ALTER VIEW dbo.vw_AuditTrail
AS
SELECT l.日志号,
       l.账号号,
       acc.用户名,
       COALESCE(p1.姓名, p2.姓名, p3.姓名) AS 姓名,
       COALESCE(acc.人员类型, '未知') AS 人员类型,
       l.请求ID,
       l.模块,
       l.动作,
       l.目标表,
       l.目标键,
       l.变更前,
       l.变更后,
       l.时间,
       l.IP,
       l.结果,
       l.耗时毫秒
FROM dbo.操作日志 l
LEFT JOIN dbo.账号 acc ON acc.账号号 = l.账号号
LEFT JOIN dbo.学生 p1 ON p1.学号 = acc.学号
LEFT JOIN dbo.教师 p2 ON p2.工号 = acc.工号
LEFT JOIN dbo.教务人员 p3 ON p3.教务号 = acc.教务号;
GO
