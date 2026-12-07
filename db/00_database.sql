/*
  00_database.sql — 建库、排序规则、恢复模式
  可重复执行；由 scripts/bootstrap.ps1 以 sqlcmd -b 调用。
*/
USE master;
GO
IF DB_ID(N'CourseMgr') IS NULL
BEGIN
    CREATE DATABASE CourseMgr COLLATE Chinese_PRC_CI_AS;
END
GO
ALTER DATABASE CourseMgr SET RECOVERY SIMPLE;
GO
ALTER DATABASE CourseMgr SET READ_COMMITTED_SNAPSHOT ON WITH ROLLBACK IMMEDIATE;
GO
ALTER DATABASE CourseMgr SET ALLOW_SNAPSHOT_ISOLATION ON;
GO
USE CourseMgr;
GO
IF OBJECT_ID(N'dbo.SchemaVersion', N'U') IS NULL
BEGIN
    CREATE TABLE dbo.SchemaVersion
    (
        版本号   INT            NOT NULL CONSTRAINT PK_SchemaVersion PRIMARY KEY,
        脚本名   NVARCHAR(200)  NOT NULL,
        执行时间 DATETIME2(0)   NOT NULL CONSTRAINT DF_SchemaVersion_时间 DEFAULT SYSDATETIME()
    );
END
GO
MERGE dbo.SchemaVersion AS t
USING (SELECT 1 AS 版本号, N'00_database.sql' AS 脚本名) AS s
ON t.版本号 = s.版本号
WHEN NOT MATCHED THEN INSERT (版本号, 脚本名) VALUES (s.版本号, s.脚本名);
GO
