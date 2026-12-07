/* 02_constraints_indexes.sql — 外键、唯一/筛选索引、覆盖索引 */
USE CourseMgr;
GO
SET NOCOUNT ON;
GO

/* ---------- 外键（全部 NO ACTION） ---------- */
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_教师_学院')
    ALTER TABLE dbo.教师 ADD CONSTRAINT FK_教师_学院 FOREIGN KEY (学院号) REFERENCES dbo.学院(学院号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_专业_学院')
    ALTER TABLE dbo.专业 ADD CONSTRAINT FK_专业_学院 FOREIGN KEY (学院号) REFERENCES dbo.学院(学院号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_班级_专业')
    ALTER TABLE dbo.班级 ADD CONSTRAINT FK_班级_专业 FOREIGN KEY (专业号) REFERENCES dbo.专业(专业号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_班级_辅导员')
    ALTER TABLE dbo.班级 ADD CONSTRAINT FK_班级_辅导员 FOREIGN KEY (辅导员工号) REFERENCES dbo.教师(工号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_学生_班级')
    ALTER TABLE dbo.学生 ADD CONSTRAINT FK_学生_班级 FOREIGN KEY (班号) REFERENCES dbo.班级(班号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_课程_学院')
    ALTER TABLE dbo.课程 ADD CONSTRAINT FK_课程_学院 FOREIGN KEY (开课学院号) REFERENCES dbo.学院(学院号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_教学班_课程')
    ALTER TABLE dbo.教学班 ADD CONSTRAINT FK_教学班_课程 FOREIGN KEY (课程号) REFERENCES dbo.课程(课程号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_教学班_学期')
    ALTER TABLE dbo.教学班 ADD CONSTRAINT FK_教学班_学期 FOREIGN KEY (学期号) REFERENCES dbo.学期(学期号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_教学班_教师')
    ALTER TABLE dbo.教学班 ADD CONSTRAINT FK_教学班_教师 FOREIGN KEY (主讲工号) REFERENCES dbo.教师(工号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_培养方案_专业')
    ALTER TABLE dbo.培养方案 ADD CONSTRAINT FK_培养方案_专业 FOREIGN KEY (专业号) REFERENCES dbo.专业(专业号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_方案课程_方案')
    ALTER TABLE dbo.培养方案课程 ADD CONSTRAINT FK_方案课程_方案 FOREIGN KEY (方案号) REFERENCES dbo.培养方案(方案号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_方案课程_课程')
    ALTER TABLE dbo.培养方案课程 ADD CONSTRAINT FK_方案课程_课程 FOREIGN KEY (课程号) REFERENCES dbo.课程(课程号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_选课_学生')
    ALTER TABLE dbo.选课 ADD CONSTRAINT FK_选课_学生 FOREIGN KEY (学号) REFERENCES dbo.学生(学号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_选课_教学班')
    ALTER TABLE dbo.选课 ADD CONSTRAINT FK_选课_教学班 FOREIGN KEY (教学班号) REFERENCES dbo.教学班(教学班号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_成绩_选课')
    ALTER TABLE dbo.成绩 ADD CONSTRAINT FK_成绩_选课 FOREIGN KEY (选课号) REFERENCES dbo.选课(选课号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_助教_教学班')
    ALTER TABLE dbo.助教任命 ADD CONSTRAINT FK_助教_教学班 FOREIGN KEY (教学班号) REFERENCES dbo.教学班(教学班号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_助教_学生')
    ALTER TABLE dbo.助教任命 ADD CONSTRAINT FK_助教_学生 FOREIGN KEY (学号) REFERENCES dbo.学生(学号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_助教_教师')
    ALTER TABLE dbo.助教任命 ADD CONSTRAINT FK_助教_教师 FOREIGN KEY (任命人工号) REFERENCES dbo.教师(工号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_账号_学生')
    ALTER TABLE dbo.账号 ADD CONSTRAINT FK_账号_学生 FOREIGN KEY (学号) REFERENCES dbo.学生(学号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_账号_教师')
    ALTER TABLE dbo.账号 ADD CONSTRAINT FK_账号_教师 FOREIGN KEY (工号) REFERENCES dbo.教师(工号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_账号_教务')
    ALTER TABLE dbo.账号 ADD CONSTRAINT FK_账号_教务 FOREIGN KEY (教务号) REFERENCES dbo.教务人员(教务号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_账号角色_账号')
    ALTER TABLE dbo.账号角色 ADD CONSTRAINT FK_账号角色_账号 FOREIGN KEY (账号号) REFERENCES dbo.账号(账号号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_账号角色_角色')
    ALTER TABLE dbo.账号角色 ADD CONSTRAINT FK_账号角色_角色 FOREIGN KEY (角色号) REFERENCES dbo.角色(角色号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_角色权限_角色')
    ALTER TABLE dbo.角色权限 ADD CONSTRAINT FK_角色权限_角色 FOREIGN KEY (角色号) REFERENCES dbo.角色(角色号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_角色权限_权限')
    ALTER TABLE dbo.角色权限 ADD CONSTRAINT FK_角色权限_权限 FOREIGN KEY (权限号) REFERENCES dbo.权限(权限号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_审批_学期')
    ALTER TABLE dbo.审批单 ADD CONSTRAINT FK_审批_学期 FOREIGN KEY (学期号) REFERENCES dbo.学期(学期号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_审批_提交人')
    ALTER TABLE dbo.审批单 ADD CONSTRAINT FK_审批_提交人 FOREIGN KEY (提交人账号) REFERENCES dbo.账号(账号号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_审批记录_审批')
    ALTER TABLE dbo.审批记录 ADD CONSTRAINT FK_审批记录_审批 FOREIGN KEY (审批号) REFERENCES dbo.审批单(审批号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_审批记录_审批人')
    ALTER TABLE dbo.审批记录 ADD CONSTRAINT FK_审批记录_审批人 FOREIGN KEY (审批人账号) REFERENCES dbo.账号(账号号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_登录日志_账号')
    ALTER TABLE dbo.登录日志 ADD CONSTRAINT FK_登录日志_账号 FOREIGN KEY (账号号) REFERENCES dbo.账号(账号号);
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_操作日志_账号')
    ALTER TABLE dbo.操作日志 ADD CONSTRAINT FK_操作日志_账号 FOREIGN KEY (账号号) REFERENCES dbo.账号(账号号);
GO

/* ---------- 普通索引 ---------- */
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_学生_班号' AND object_id = OBJECT_ID(N'dbo.学生'))
    CREATE INDEX IX_学生_班号 ON dbo.学生(班号);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_教师_学院号' AND object_id = OBJECT_ID(N'dbo.教师'))
    CREATE INDEX IX_教师_学院号 ON dbo.教师(学院号);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_课程_名称' AND object_id = OBJECT_ID(N'dbo.课程'))
    CREATE INDEX IX_课程_名称 ON dbo.课程(课程名);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_课程_学院' AND object_id = OBJECT_ID(N'dbo.课程'))
    CREATE INDEX IX_课程_学院 ON dbo.课程(开课学院号);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_教学班_学期课程' AND object_id = OBJECT_ID(N'dbo.教学班'))
    CREATE INDEX IX_教学班_学期课程 ON dbo.教学班(学期号, 课程号);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_教学班_教师' AND object_id = OBJECT_ID(N'dbo.教学班'))
    CREATE INDEX IX_教学班_教师 ON dbo.教学班(主讲工号, 学期号);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_选课_学号' AND object_id = OBJECT_ID(N'dbo.选课'))
    CREATE INDEX IX_选课_学号 ON dbo.选课(学号, 状态) INCLUDE (教学班号);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_选课_教学班' AND object_id = OBJECT_ID(N'dbo.选课'))
    CREATE INDEX IX_选课_教学班 ON dbo.选课(教学班号, 状态) INCLUDE (学号);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_成绩_状态' AND object_id = OBJECT_ID(N'dbo.成绩'))
    CREATE INDEX IX_成绩_状态 ON dbo.成绩(状态) INCLUDE (选课号);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_审批_状态_节点' AND object_id = OBJECT_ID(N'dbo.审批单'))
    CREATE INDEX IX_审批_状态_节点 ON dbo.审批单(状态, 当前节点, 提交时间 DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_登录日志_账号' AND object_id = OBJECT_ID(N'dbo.登录日志'))
    CREATE INDEX IX_登录日志_账号 ON dbo.登录日志(账号号, 时间 DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_登录日志_时间' AND object_id = OBJECT_ID(N'dbo.登录日志'))
    CREATE INDEX IX_登录日志_时间 ON dbo.登录日志(时间 DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_操作日志_时间' AND object_id = OBJECT_ID(N'dbo.操作日志'))
    CREATE INDEX IX_操作日志_时间 ON dbo.操作日志(时间 DESC) INCLUDE (账号号, 动作);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_操作日志_账号' AND object_id = OBJECT_ID(N'dbo.操作日志'))
    CREATE INDEX IX_操作日志_账号 ON dbo.操作日志(账号号, 时间 DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'IX_助教_学生' AND object_id = OBJECT_ID(N'dbo.助教任命'))
    CREATE INDEX IX_助教_学生 ON dbo.助教任命(学号, 状态);
GO

/* ---------- 筛选唯一索引 ---------- */
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_学期_当前' AND object_id = OBJECT_ID(N'dbo.学期'))
    CREATE UNIQUE INDEX UX_学期_当前 ON dbo.学期(是否当前) WHERE 是否当前 = 1;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_选课_有效' AND object_id = OBJECT_ID(N'dbo.选课'))
    CREATE UNIQUE INDEX UX_选课_有效 ON dbo.选课(学号, 教学班号) WHERE 状态 = '已选';
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_审批_待办' AND object_id = OBJECT_ID(N'dbo.审批单'))
    CREATE UNIQUE INDEX UX_审批_待办 ON dbo.审批单(业务类型, 业务键) WHERE 状态 = '待审批';
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_账号_学号' AND object_id = OBJECT_ID(N'dbo.账号'))
    CREATE UNIQUE INDEX UX_账号_学号 ON dbo.账号(学号) WHERE 学号 IS NOT NULL;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_账号_工号' AND object_id = OBJECT_ID(N'dbo.账号'))
    CREATE UNIQUE INDEX UX_账号_工号 ON dbo.账号(工号) WHERE 工号 IS NOT NULL;
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'UX_账号_教务号' AND object_id = OBJECT_ID(N'dbo.账号'))
    CREATE UNIQUE INDEX UX_账号_教务号 ON dbo.账号(教务号) WHERE 教务号 IS NOT NULL;
GO
