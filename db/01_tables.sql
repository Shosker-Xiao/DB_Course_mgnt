/* 01_tables.sql — 23 张表（可重复执行） */
USE CourseMgr;
GO
SET NOCOUNT ON;
GO

/* ========== 1. 学院 ========== */
IF OBJECT_ID(N'dbo.学院', N'U') IS NULL
CREATE TABLE dbo.学院
(
    学院号     CHAR(4)        NOT NULL CONSTRAINT PK_学院 PRIMARY KEY,
    学院名     NVARCHAR(40)   NOT NULL CONSTRAINT UQ_学院_名称 UNIQUE,
    院长工号   CHAR(8)        NULL,
    办公电话   VARCHAR(20)    NULL,
    是否启用   BIT            NOT NULL CONSTRAINT DF_学院_启用 DEFAULT 1
);
GO

/* ========== 2. 教师 ========== */
IF OBJECT_ID(N'dbo.教师', N'U') IS NULL
CREATE TABLE dbo.教师
(
    工号       CHAR(8)        NOT NULL CONSTRAINT PK_教师 PRIMARY KEY,
    姓名       NVARCHAR(30)   NOT NULL,
    性别       NCHAR(1)       NOT NULL CONSTRAINT CK_教师_性别 CHECK (性别 IN (N'男', N'女')),
    职称       VARCHAR(10)    NULL CONSTRAINT CK_教师_职称 CHECK (职称 IN ('助教', '讲师', '副教授', '教授')),
    学院号     CHAR(4)        NOT NULL,
    邮箱       VARCHAR(80)    NULL
);
GO
IF NOT EXISTS (SELECT 1 FROM sys.foreign_keys WHERE name = N'FK_学院_院长')
    ALTER TABLE dbo.学院 ADD CONSTRAINT FK_学院_院长 FOREIGN KEY (院长工号) REFERENCES dbo.教师(工号);
GO

/* ========== 3. 专业 ========== */
IF OBJECT_ID(N'dbo.专业', N'U') IS NULL
CREATE TABLE dbo.专业
(
    专业号     CHAR(6)        NOT NULL CONSTRAINT PK_专业 PRIMARY KEY,
    专业名     NVARCHAR(40)   NOT NULL,
    学院号     CHAR(4)        NOT NULL,
    CONSTRAINT UQ_专业_名称 UNIQUE (学院号, 专业名)
);
GO

/* ========== 4. 班级 ========== */
IF OBJECT_ID(N'dbo.班级', N'U') IS NULL
CREATE TABLE dbo.班级
(
    班号       CHAR(10)       NOT NULL CONSTRAINT PK_班级 PRIMARY KEY,
    专业号     CHAR(6)        NOT NULL,
    年级       SMALLINT       NOT NULL CONSTRAINT CK_班级_年级 CHECK (年级 BETWEEN 2000 AND 2100),
    班名       NVARCHAR(30)   NOT NULL,
    辅导员工号 CHAR(8)        NULL,
    CONSTRAINT UQ_班级_名称 UNIQUE (专业号, 年级, 班名)
);
GO

/* ========== 5. 学生 ========== */
IF OBJECT_ID(N'dbo.学生', N'U') IS NULL
CREATE TABLE dbo.学生
(
    学号       CHAR(10)       NOT NULL CONSTRAINT PK_学生 PRIMARY KEY,
    姓名       NVARCHAR(30)   NOT NULL,
    性别       NCHAR(1)       NOT NULL CONSTRAINT CK_学生_性别 CHECK (性别 IN (N'男', N'女')),
    籍贯       NVARCHAR(40)   NULL,
    出生日期   DATE           NULL,
    班号       CHAR(10)       NOT NULL,
    入学年份   SMALLINT       NOT NULL CONSTRAINT CK_学生_入学年份 CHECK (入学年份 BETWEEN 2000 AND 2100),
    学籍状态   VARCHAR(8)     NOT NULL CONSTRAINT DF_学生_学籍 DEFAULT '在读'
                                       CONSTRAINT CK_学生_学籍 CHECK (学籍状态 IN ('在读', '休学', '退学', '毕业')),
    手机       VARCHAR(20)    NULL,
    邮箱       VARCHAR(80)    NULL,
    创建时间   DATETIME2(0)   NOT NULL CONSTRAINT DF_学生_创建 DEFAULT SYSDATETIME()
);
GO

/* ========== 6. 教务人员 ========== */
IF OBJECT_ID(N'dbo.教务人员', N'U') IS NULL
CREATE TABLE dbo.教务人员
(
    教务号     CHAR(8)        NOT NULL CONSTRAINT PK_教务人员 PRIMARY KEY,
    姓名       NVARCHAR(30)   NOT NULL,
    部门       NVARCHAR(40)   NOT NULL,
    职务       VARCHAR(20)    NULL,
    邮箱       VARCHAR(80)    NULL
);
GO

/* ========== 7. 课程 ========== */
IF OBJECT_ID(N'dbo.课程', N'U') IS NULL
CREATE TABLE dbo.课程
(
    课程号     CHAR(8)        NOT NULL CONSTRAINT PK_课程 PRIMARY KEY,
    课程名     NVARCHAR(60)   NOT NULL,
    学分       DECIMAL(3,1)   NOT NULL CONSTRAINT CK_课程_学分 CHECK (学分 BETWEEN 0.5 AND 10),
    学时       SMALLINT       NOT NULL CONSTRAINT CK_课程_学时 CHECK (学时 BETWEEN 8 AND 200),
    课程性质   VARCHAR(8)     NOT NULL CONSTRAINT CK_课程_性质 CHECK (课程性质 IN ('必修', '选修', '通识')),
    开课学院号 CHAR(4)        NOT NULL,
    是否开设   BIT            NOT NULL CONSTRAINT DF_课程_开设 DEFAULT 1,
    创建时间   DATETIME2(0)   NOT NULL CONSTRAINT DF_课程_创建 DEFAULT SYSDATETIME()
);
GO

/* ========== 8. 学期 ========== */
IF OBJECT_ID(N'dbo.学期', N'U') IS NULL
CREATE TABLE dbo.学期
(
    学期号     CHAR(11)       NOT NULL CONSTRAINT PK_学期 PRIMARY KEY,
    学年       VARCHAR(9)     NOT NULL,
    学期序     TINYINT        NOT NULL CONSTRAINT CK_学期_序 CHECK (学期序 IN (1, 2, 3)),
    选课开始   DATETIME2(0)   NOT NULL,
    选课结束   DATETIME2(0)   NOT NULL,
    教学开始   DATE           NOT NULL,
    教学结束   DATE           NOT NULL,
    是否当前   BIT            NOT NULL CONSTRAINT DF_学期_当前 DEFAULT 0,
    状态       VARCHAR(8)     NOT NULL CONSTRAINT CK_学期_状态 CHECK (状态 IN ('未开始', '进行中', '已结束')),
    CONSTRAINT CK_学期_窗口 CHECK (选课结束 >= 选课开始)
);
GO

/* ========== 9. 教学班 ========== */
IF OBJECT_ID(N'dbo.教学班', N'U') IS NULL
CREATE TABLE dbo.教学班
(
    教学班号   INT            NOT NULL IDENTITY(1,1) CONSTRAINT PK_教学班 PRIMARY KEY,
    课程号     CHAR(8)        NOT NULL,
    学期号     CHAR(11)       NOT NULL,
    主讲工号   CHAR(8)        NULL,
    班序       TINYINT        NOT NULL CONSTRAINT DF_教学班_班序 DEFAULT 1,
    上课时间   VARCHAR(60)    NOT NULL,
    上课地点   NVARCHAR(40)   NOT NULL,
    容量       SMALLINT       NOT NULL CONSTRAINT CK_教学班_容量 CHECK (容量 BETWEEN 1 AND 300),
    已选人数   SMALLINT       NOT NULL CONSTRAINT DF_教学班_已选 DEFAULT 0
                                       CONSTRAINT CK_教学班_已选 CHECK (已选人数 >= 0),
    状态       VARCHAR(8)     NOT NULL CONSTRAINT DF_教学班_状态 DEFAULT '草稿'
                                       CONSTRAINT CK_教学班_状态 CHECK (状态 IN ('草稿', '待审批', '已驳回', '可选', '已停开', '已结课')),
    备注       NVARCHAR(200)  NULL,
    创建时间   DATETIME2(0)   NOT NULL CONSTRAINT DF_教学班_创建 DEFAULT SYSDATETIME(),
    更新时间   DATETIME2(0)   NOT NULL CONSTRAINT DF_教学班_更新 DEFAULT SYSDATETIME(),
    CONSTRAINT UQ_教学班_课程学期班序 UNIQUE (课程号, 学期号, 班序),
    CONSTRAINT CK_教学班_人数 CHECK (已选人数 <= 容量)
);
GO

/* ========== 10. 培养方案 ========== */
IF OBJECT_ID(N'dbo.培养方案', N'U') IS NULL
CREATE TABLE dbo.培养方案
(
    方案号     INT            NOT NULL IDENTITY(1,1) CONSTRAINT PK_培养方案 PRIMARY KEY,
    专业号     CHAR(6)        NOT NULL,
    入学年级   SMALLINT       NOT NULL CONSTRAINT CK_培养方案_年级 CHECK (入学年级 BETWEEN 2000 AND 2100),
    版本       SMALLINT       NOT NULL CONSTRAINT DF_培养方案_版本 DEFAULT 1,
    总学分     DECIMAL(4,1)   NOT NULL CONSTRAINT CK_培养方案_总学分 CHECK (总学分 BETWEEN 0 AND 300),
    状态       VARCHAR(8)     NOT NULL CONSTRAINT DF_培养方案_状态 DEFAULT '草稿'
                                   CONSTRAINT CK_培养方案_状态 CHECK (状态 IN ('草稿', '生效', '停用')),
    生效日期   DATE           NULL,
    创建时间   DATETIME2(0)   NOT NULL CONSTRAINT DF_培养方案_创建 DEFAULT SYSDATETIME(),
    CONSTRAINT UQ_培养方案_版本 UNIQUE (专业号, 入学年级, 版本)
);
GO

/* ========== 11. 培养方案课程 ========== */
IF OBJECT_ID(N'dbo.培养方案课程', N'U') IS NULL
CREATE TABLE dbo.培养方案课程
(
    方案号     INT            NOT NULL,
    课程号     CHAR(8)        NOT NULL,
    建议学期   TINYINT        NOT NULL CONSTRAINT CK_方案课程_学期 CHECK (建议学期 BETWEEN 1 AND 8),
    课程属性   VARCHAR(8)     NOT NULL CONSTRAINT CK_方案课程_属性 CHECK (课程属性 IN ('必修', '选修')),
    学分       DECIMAL(3,1)   NOT NULL CONSTRAINT CK_方案课程_学分 CHECK (学分 BETWEEN 0.5 AND 10),
    CONSTRAINT PK_培养方案课程 PRIMARY KEY (方案号, 课程号)
);
GO

/* ========== 12. 选课 ========== */
IF OBJECT_ID(N'dbo.选课', N'U') IS NULL
CREATE TABLE dbo.选课
(
    选课号     BIGINT         NOT NULL IDENTITY(1,1) CONSTRAINT PK_选课 PRIMARY KEY,
    学号       CHAR(10)       NOT NULL,
    教学班号   INT            NOT NULL,
    选课时间   DATETIME2(0)   NOT NULL CONSTRAINT DF_选课_时间 DEFAULT SYSDATETIME(),
    选课来源   VARCHAR(8)     NOT NULL CONSTRAINT DF_选课_来源 DEFAULT '正常'
                                   CONSTRAINT CK_选课_来源 CHECK (选课来源 IN ('正常', '重修', '特殊')),
    状态       VARCHAR(8)     NOT NULL CONSTRAINT DF_选课_状态 DEFAULT '已选'
                                   CONSTRAINT CK_选课_状态 CHECK (状态 IN ('已选', '已退')),
    退课时间   DATETIME2(0)   NULL
);
GO

/* ========== 13. 成绩 ========== */
IF OBJECT_ID(N'dbo.成绩', N'U') IS NULL
CREATE TABLE dbo.成绩
(
    选课号         BIGINT         NOT NULL CONSTRAINT PK_成绩 PRIMARY KEY,
    平时成绩       DECIMAL(5,2)   NULL CONSTRAINT CK_成绩_平时 CHECK (平时成绩 BETWEEN 0 AND 100),
    期末成绩       DECIMAL(5,2)   NULL CONSTRAINT CK_成绩_期末 CHECK (期末成绩 BETWEEN 0 AND 100),
    总评           DECIMAL(5,2)   NULL CONSTRAINT CK_成绩_总评 CHECK (总评 BETWEEN 0 AND 100),
    绩点           DECIMAL(3,2)   NULL CONSTRAINT CK_成绩_绩点 CHECK (绩点 BETWEEN 0 AND 5),
    状态           VARCHAR(12)    NOT NULL CONSTRAINT DF_成绩_状态 DEFAULT '未录入'
                                    CONSTRAINT CK_成绩_状态 CHECK (状态 IN ('未录入', '待教师审核', '待教务审核', '已发布', '已退回')),
    录入人类型     VARCHAR(6)     NULL CONSTRAINT CK_成绩_录入类型 CHECK (录入人类型 IN ('助教', '教师')),
    录入人工号     CHAR(8)        NULL,
    录入时间       DATETIME2(0)   NULL,
    教师审核人工号 CHAR(8)        NULL,
    教师审核时间   DATETIME2(0)   NULL,
    教务审核人工号 CHAR(8)        NULL,
    教务审核时间   DATETIME2(0)   NULL,
    发布时间       DATETIME2(0)   NULL,
    版本号         INT            NOT NULL CONSTRAINT DF_成绩_版本 DEFAULT 1,
    备注           NVARCHAR(200)  NULL,
    行版本         ROWVERSION
);
GO

/* ========== 14. 助教任命 ========== */
IF OBJECT_ID(N'dbo.助教任命', N'U') IS NULL
CREATE TABLE dbo.助教任命
(
    任命号     INT            NOT NULL IDENTITY(1,1) CONSTRAINT PK_助教任命 PRIMARY KEY,
    教学班号   INT            NOT NULL,
    学号       CHAR(10)       NOT NULL,
    任命人工号 CHAR(8)        NOT NULL,
    任命时间   DATETIME2(0)   NOT NULL CONSTRAINT DF_助教_时间 DEFAULT SYSDATETIME(),
    状态       VARCHAR(8)     NOT NULL CONSTRAINT DF_助教_状态 DEFAULT '有效'
                                   CONSTRAINT CK_助教_状态 CHECK (状态 IN ('有效', '已解除')),
    职责       NVARCHAR(100)  NULL,
    CONSTRAINT UQ_助教_班学生 UNIQUE (教学班号, 学号)
);
GO

/* ========== 15. 角色 ========== */
IF OBJECT_ID(N'dbo.角色', N'U') IS NULL
CREATE TABLE dbo.角色
(
    角色号     TINYINT        NOT NULL IDENTITY(1,1) CONSTRAINT PK_角色 PRIMARY KEY,
    角色码     VARCHAR(20)    NOT NULL CONSTRAINT UQ_角色_码 UNIQUE,
    角色名     NVARCHAR(20)   NOT NULL,
    说明       NVARCHAR(100)  NULL,
    是否内置   BIT            NOT NULL CONSTRAINT DF_角色_内置 DEFAULT 1
);
GO

/* ========== 16. 权限 ========== */
IF OBJECT_ID(N'dbo.权限', N'U') IS NULL
CREATE TABLE dbo.权限
(
    权限号     SMALLINT       NOT NULL IDENTITY(1,1) CONSTRAINT PK_权限 PRIMARY KEY,
    权限码     VARCHAR(40)    NOT NULL CONSTRAINT UQ_权限_码 UNIQUE,
    资源       VARCHAR(20)    NOT NULL,
    动作       VARCHAR(20)    NOT NULL,
    说明       NVARCHAR(100)  NULL
);
GO

/* ========== 17. 账号 ========== */
IF OBJECT_ID(N'dbo.账号', N'U') IS NULL
CREATE TABLE dbo.账号
(
    账号号     INT            NOT NULL IDENTITY(1,1) CONSTRAINT PK_账号 PRIMARY KEY,
    用户名     VARCHAR(40)    NOT NULL CONSTRAINT UQ_账号_用户名 UNIQUE,
    密码哈希   VARCHAR(255)   NOT NULL,
    哈希参数   VARCHAR(60)    NOT NULL CONSTRAINT DF_账号_哈希参数 DEFAULT 'argon2id',
    人员类型   VARCHAR(6)     NOT NULL CONSTRAINT CK_账号_人员类型 CHECK (人员类型 IN ('学生', '教师', '教务')),
    学号       CHAR(10)       NULL,
    工号       CHAR(8)        NULL,
    教务号     CHAR(8)        NULL,
    状态       VARCHAR(8)     NOT NULL CONSTRAINT DF_账号_状态 DEFAULT '待审核'
                              CONSTRAINT CK_账号_状态 CHECK (状态 IN ('待审核', '正常', '停用', '锁定')),
    失败次数   TINYINT        NOT NULL CONSTRAINT DF_账号_失败次数 DEFAULT 0,
    锁定至     DATETIME2(0)   NULL,
    上次登录   DATETIME2(0)   NULL,
    密码更新时间 DATETIME2(0) NULL,
    会话版本   INT            NOT NULL CONSTRAINT DF_账号_会话版本 DEFAULT 1,
    创建时间   DATETIME2(0)   NOT NULL CONSTRAINT DF_账号_创建 DEFAULT SYSDATETIME(),
    CONSTRAINT CK_账号_人员 CHECK (
        (学号 IS NOT NULL AND 工号 IS NULL AND 教务号 IS NULL) OR
        (学号 IS NULL AND 工号 IS NOT NULL AND 教务号 IS NULL) OR
        (学号 IS NULL AND 工号 IS NULL AND 教务号 IS NOT NULL))
);
GO

/* ========== 18. 账号角色 ========== */
IF OBJECT_ID(N'dbo.账号角色', N'U') IS NULL
CREATE TABLE dbo.账号角色
(
    账号号     INT            NOT NULL,
    角色号     TINYINT        NOT NULL,
    范围类型   VARCHAR(8)     NOT NULL CONSTRAINT CK_账号角色_范围 CHECK (范围类型 IN ('GLOBAL', 'SELF', 'SECTION', 'COLLEGE')),
    范围值     VARCHAR(20)    NOT NULL CONSTRAINT DF_账号角色_范围值 DEFAULT '0',
    授予人账号 INT            NULL,
    授予时间   DATETIME2(0)   NOT NULL CONSTRAINT DF_账号角色_授予时间 DEFAULT SYSDATETIME(),
    失效时间   DATETIME2(0)   NULL,
    CONSTRAINT PK_账号角色 PRIMARY KEY (账号号, 角色号, 范围值)
);
GO

/* ========== 19. 角色权限 ========== */
IF OBJECT_ID(N'dbo.角色权限', N'U') IS NULL
CREATE TABLE dbo.角色权限
(
    角色号     TINYINT        NOT NULL,
    权限号     SMALLINT       NOT NULL,
    CONSTRAINT PK_角色权限 PRIMARY KEY (角色号, 权限号)
);
GO

/* ========== 20. 审批单 ========== */
IF OBJECT_ID(N'dbo.审批单', N'U') IS NULL
CREATE TABLE dbo.审批单
(
    审批号     BIGINT         NOT NULL IDENTITY(1,1) CONSTRAINT PK_审批单 PRIMARY KEY,
    业务类型   VARCHAR(12)    NOT NULL CONSTRAINT CK_审批_业务类型 CHECK (业务类型 IN ('开课', '成绩发布', '特殊选课', '成绩更正')),
    业务键     VARCHAR(40)    NOT NULL,
    学期号     CHAR(11)       NULL,
    提交人账号 INT            NOT NULL,
    提交时间   DATETIME2(0)   NOT NULL CONSTRAINT DF_审批_提交 DEFAULT SYSDATETIME(),
    状态       VARCHAR(8)     NOT NULL CONSTRAINT DF_审批_状态 DEFAULT '待审批'
                              CONSTRAINT CK_审批_状态 CHECK (状态 IN ('待审批', '已通过', '已驳回', '已撤回')),
    当前节点   VARCHAR(12)    NOT NULL,
    完成时间   DATETIME2(0)   NULL,
    摘要       NVARCHAR(200)  NULL,
    幂等键     VARCHAR(64)    NULL,
    CONSTRAINT UQ_审批_幂等 UNIQUE (业务类型, 业务键, 幂等键)
);
GO

/* ========== 21. 审批记录 ========== */
IF OBJECT_ID(N'dbo.审批记录', N'U') IS NULL
CREATE TABLE dbo.审批记录
(
    记录号     BIGINT         NOT NULL IDENTITY(1,1) CONSTRAINT PK_审批记录 PRIMARY KEY,
    审批号     BIGINT         NOT NULL,
    节点       VARCHAR(12)    NOT NULL,
    审批人账号 INT            NOT NULL,
    动作       VARCHAR(8)     NOT NULL CONSTRAINT CK_审批记录_动作 CHECK (动作 IN ('通过', '驳回', '撤回', '转交')),
    意见       NVARCHAR(200)  NULL,
    时间       DATETIME2(0)   NOT NULL CONSTRAINT DF_审批记录_时间 DEFAULT SYSDATETIME()
);
GO

/* ========== 22. 登录日志 ========== */
IF OBJECT_ID(N'dbo.登录日志', N'U') IS NULL
CREATE TABLE dbo.登录日志
(
    日志号     BIGINT         NOT NULL IDENTITY(1,1) CONSTRAINT PK_登录日志 PRIMARY KEY,
    账号号     INT            NULL,
    用户名     VARCHAR(40)    NOT NULL,
    时间       DATETIME2(0)   NOT NULL CONSTRAINT DF_登录日志_时间 DEFAULT SYSDATETIME(),
    IP         VARCHAR(45)    NULL,
    UA         VARCHAR(200)   NULL,
    结果       VARCHAR(4)     NOT NULL CONSTRAINT CK_登录日志_结果 CHECK (结果 IN ('成功', '失败')),
    原因       VARCHAR(40)    NULL
);
GO

/* ========== 23. 操作日志 ========== */
IF OBJECT_ID(N'dbo.操作日志', N'U') IS NULL
CREATE TABLE dbo.操作日志
(
    日志号     BIGINT         NOT NULL IDENTITY(1,1) CONSTRAINT PK_操作日志 PRIMARY KEY,
    账号号     INT            NULL,
    请求ID     CHAR(32)       NULL,
    模块       VARCHAR(20)    NOT NULL,
    动作       VARCHAR(30)    NOT NULL,
    目标表     VARCHAR(30)    NULL,
    目标键     VARCHAR(40)    NULL,
    变更前     NVARCHAR(MAX)  NULL,
    变更后     NVARCHAR(MAX)  NULL,
    时间       DATETIME2(0)   NOT NULL CONSTRAINT DF_操作日志_时间 DEFAULT SYSDATETIME(),
    IP         VARCHAR(45)    NULL,
    结果       VARCHAR(4)     NOT NULL CONSTRAINT CK_操作日志_结果 CHECK (结果 IN ('成功', '失败')),
    耗时毫秒   INT            NULL
);
GO
