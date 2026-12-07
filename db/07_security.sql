/* 07_security.sql — 登录、角色、最小权限、RLS 兜底 */
USE CourseMgr;
GO
SET NOCOUNT ON;
GO

/* ---------- 应用登录 app_svc ---------- */
IF NOT EXISTS (SELECT 1 FROM sys.sql_logins WHERE name = N'app_svc')
    CREATE LOGIN app_svc WITH PASSWORD = 'AppSvc!2026', CHECK_POLICY = OFF, CHECK_EXPIRATION = OFF;
GO
IF NOT EXISTS (SELECT 1 FROM sys.database_principals WHERE name = N'app_svc')
    CREATE USER app_svc FOR LOGIN app_svc;
GO
IF IS_ROLEMEMBER('db_datareader', 'app_svc') = 0 ALTER ROLE db_datareader ADD MEMBER app_svc;
IF IS_ROLEMEMBER('db_datawriter', 'app_svc') = 0 ALTER ROLE db_datawriter ADD MEMBER app_svc;
GRANT EXECUTE TO app_svc;
GO

/* ---------- 外模式角色（演示最小权限；未绑定登录，可后续映射） ---------- */
IF DATABASE_PRINCIPAL_ID(N'db_student') IS NULL CREATE ROLE db_student AUTHORIZATION dbo;
IF DATABASE_PRINCIPAL_ID(N'db_teacher') IS NULL CREATE ROLE db_teacher AUTHORIZATION dbo;
IF DATABASE_PRINCIPAL_ID(N'db_ta')      IS NULL CREATE ROLE db_ta AUTHORIZATION dbo;
IF DATABASE_PRINCIPAL_ID(N'db_affairs') IS NULL CREATE ROLE db_affairs AUTHORIZATION dbo;
IF DATABASE_PRINCIPAL_ID(N'db_auditor') IS NULL CREATE ROLE db_auditor AUTHORIZATION dbo;
GO
GRANT SELECT ON dbo.vw_StudentSchedule TO db_student;
GRANT SELECT ON dbo.vw_StudentTranscript TO db_student;
GRANT SELECT ON dbo.vw_MyPlanProgress TO db_student;
GRANT SELECT ON dbo.vw_TeacherSectionRoster TO db_teacher;
GRANT SELECT ON dbo.vw_TASectionRoster TO db_ta;
GRANT SELECT ON dbo.vw_PendingApprovals TO db_affairs;
GRANT SELECT ON dbo.vw_CourseStats TO db_affairs;
GRANT SELECT ON dbo.vw_AuditTrail TO db_auditor;
GRANT SELECT ON dbo.登录日志 TO db_auditor;
DENY UPDATE, DELETE ON dbo.操作日志 TO app_svc;
DENY UPDATE, DELETE ON dbo.登录日志 TO app_svc;
GO

/* ---------- 成绩行级安全：未设置上下文 -> 返回空（失败关闭） ---------- */
/* 注意：必须先移除引用该函数的 SECURITY POLICY，否则 CREATE OR ALTER 会失败 */
IF EXISTS (SELECT 1 FROM sys.security_policies WHERE name = N'ScoreFilter')
    DROP SECURITY POLICY dbo.ScoreFilter;
GO
CREATE OR ALTER FUNCTION dbo.fn_ScoreAccessPredicate (@选课号 BIGINT)
RETURNS TABLE
WITH SCHEMABINDING
AS
RETURN
    SELECT 1 AS ok
    WHERE CAST(SESSION_CONTEXT(N'role') AS VARCHAR(20)) IN ('affairs', 'auditor', 'sysadmin')
       OR EXISTS (
            SELECT 1
            FROM dbo.选课 e
            JOIN dbo.教学班 s ON s.教学班号 = e.教学班号
            WHERE e.选课号 = @选课号
              AND (
                    e.学号 = TRY_CONVERT(CHAR(10), SESSION_CONTEXT(N'student_id'))
                    OR s.主讲工号 = TRY_CONVERT(CHAR(8), SESSION_CONTEXT(N'teacher_id'))
                    OR EXISTS (SELECT 1 FROM dbo.助教任命 t
                               WHERE t.教学班号 = s.教学班号
                                 AND t.学号 = TRY_CONVERT(CHAR(10), SESSION_CONTEXT(N'student_id'))
                                 AND t.状态 = '有效')
                  )
          );
GO
CREATE SECURITY POLICY dbo.ScoreFilter
    ADD FILTER PREDICATE dbo.fn_ScoreAccessPredicate(选课号) ON dbo.成绩
    WITH (STATE = ON);
GO

/* 记录脚本版本 */
MERGE dbo.SchemaVersion AS t
USING (SELECT 7 AS 版本号, N'07_security.sql' AS 脚本名) AS s
ON t.版本号 = s.版本号
WHEN NOT MATCHED THEN INSERT (版本号, 脚本名) VALUES (s.版本号, s.脚本名);
GO
