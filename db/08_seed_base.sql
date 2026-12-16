/* 08_seed_base.sql — 学院/专业/班级/教师/课程/学期/角色权限/演示账号 */
USE CourseMgr;
GO
SET NOCOUNT ON;
GO

/* ---------- 角色 ---------- */
IF NOT EXISTS (SELECT 1 FROM dbo.角色)
INSERT dbo.角色(角色码, 角色名, 说明) VALUES
('student',  N'学生',     N'选课、查成绩、看培养方案'),
('ta',       N'助教',     N'在任教班录入成绩、看名单'),
('teacher',  N'教师',     N'开课申请、成绩审核、助教任命'),
('affairs',  N'教务',     N'审批、课程与教学班管理、统计'),
('auditor',  N'审计员',   N'只读审计日志与统计'),
('sysadmin', N'系统管理员', N'账号与角色管理');
GO

/* ---------- 权限点 ---------- */
IF NOT EXISTS (SELECT 1 FROM dbo.权限)
INSERT dbo.权限(权限码, 资源, 动作, 说明) VALUES
('course.view', 'course', 'view', N'查看课程'), ('course.manage', 'course', 'manage', N'维护课程'),
('section.open', 'section', 'open', N'申请开课'), ('section.approve', 'section', 'approve', N'审批开课'),
('section.assign_teacher', 'section', 'assign_teacher', N'指派教师'),
('enroll.select', 'enroll', 'select', N'选课'), ('enroll.drop', 'enroll', 'drop', N'退课'),
('enroll.view_section', 'enroll', 'view_section', N'查看名单'),
('score.entry', 'score', 'entry', N'录入成绩'), ('score.review', 'score', 'review', N'审核成绩'),
('score.publish', 'score', 'publish', N'发布成绩'), ('score.view_self', 'score', 'view_self', N'查看本人成绩'),
('ta.assign', 'ta', 'assign', N'任命助教'), ('plan.view', 'plan', 'view', N'查看培养方案'),
('plan.manage', 'plan', 'manage', N'维护培养方案'), ('stats.view', 'stats', 'view', N'查看统计'),
('audit.view', 'audit', 'view', N'查看审计'), ('user.manage', 'user', 'manage', N'账号管理'),
('role.assign', 'role', 'assign', N'角色分配'), ('system.param', 'system', 'param', N'系统参数'),
('data.import', 'data', 'import', N'数据导入'), ('data.export', 'data', 'export', N'数据导出');
GO

/* ---------- 角色-权限 ---------- */
IF NOT EXISTS (SELECT 1 FROM dbo.角色权限)
INSERT dbo.角色权限(角色号, 权限号)
SELECT r.角色号, p.权限号
FROM dbo.角色 r
JOIN dbo.权限 p ON 1 = 1
WHERE (r.角色码 = 'student' AND p.权限码 IN ('course.view','enroll.select','enroll.drop','score.view_self','plan.view','stats.view'))
   OR (r.角色码 = 'ta'      AND p.权限码 IN ('course.view','enroll.select','enroll.drop','enroll.view_section','score.entry','score.view_self','plan.view','stats.view'))
   OR (r.角色码 = 'teacher' AND p.权限码 IN ('course.view','section.open','enroll.view_section','score.entry','score.review','ta.assign','stats.view','data.export'))
   OR (r.角色码 = 'affairs' AND p.权限码 IN ('course.view','course.manage','section.approve','section.assign_teacher','enroll.view_section','score.review','score.publish','plan.view','plan.manage','stats.view','data.import','data.export','user.manage'))
   OR (r.角色码 = 'auditor' AND p.权限码 IN ('stats.view','audit.view','data.export'))
   OR (r.角色码 = 'sysadmin');
GO

/* ---------- 学院 ---------- */
IF NOT EXISTS (SELECT 1 FROM dbo.学院)
INSERT dbo.学院(学院号, 学院名, 办公电话) VALUES
('C001', N'计算机学院',   '010-62780001'),
('C002', N'数学学院',     '010-62780002'),
('C003', N'物理学院',     '010-62780003'),
('C004', N'外国语学院',   '010-62780004'),
('C005', N'经济管理学院', '010-62780005');
GO

/* ---------- 专业 ---------- */
IF NOT EXISTS (SELECT 1 FROM dbo.专业)
INSERT dbo.专业(专业号, 专业名, 学院号) VALUES
('CS0001', N'计算机科学与技术', 'C001'), ('CS0002', N'软件工程', 'C001'),
('CS0003', N'人工智能', 'C001'),         ('CS0004', N'网络工程', 'C001'),
('MA0001', N'数学与应用数学', 'C002'),   ('MA0002', N'信息与计算科学', 'C002'),
('MA0003', N'统计学', 'C002'),           ('MA0004', N'应用统计', 'C002'),
('PH0001', N'物理学', 'C003'),           ('PH0002', N'应用物理学', 'C003'),
('PH0003', N'电子科学与技术', 'C003'),  ('PH0004', N'光电信息科学与工程', 'C003'),
('EN0001', N'英语', 'C004'),             ('EN0002', N'日语', 'C004'),
('EN0003', N'翻译', 'C004'),             ('EN0004', N'商务英语', 'C004'),
('BU0001', N'工商管理', 'C005'),         ('BU0002', N'会计学', 'C005'),
('BU0003', N'金融学', 'C005'),           ('BU0004', N'市场营销', 'C005');
GO

/* ---------- 教师 150（每学院 30） ---------- */
IF NOT EXISTS (SELECT 1 FROM dbo.教师)
BEGIN
    ;WITH 姓 AS (
        SELECT * FROM (VALUES (1,N'张'),(2,N'王'),(3,N'李'),(4,N'赵'),(5,N'陈'),(6,N'刘'),(7,N'杨'),(8,N'黄'),(9,N'周'),(10,N'吴'),
                             (11,N'徐'),(12,N'孙'),(13,N'马'),(14,N'朱'),(15,N'胡'),(16,N'郭'),(17,N'何'),(18,N'高'),(19,N'林'),(20,N'罗')) v(n,名)
    ),
    名 AS (
        SELECT * FROM (VALUES (1,N'伟'),(2,N'芳'),(3,N'娜'),(4,N'敏'),(5,N'静'),(6,N'强'),(7,N'磊'),(8,N'军'),(9,N'洋'),(10,N'勇')) v(n,名)
    ),
    人 AS (
        SELECT ROW_NUMBER() OVER (ORDER BY 姓.n, 名.n) AS rn, 姓.名 + 名.名 AS 姓名
        FROM 姓 CROSS JOIN 名
    )
    INSERT dbo.教师(工号, 姓名, 性别, 职称, 学院号, 邮箱)
    SELECT 'T' + RIGHT('0000000' + CAST(rn AS VARCHAR(7)), 7),
           姓名,
           CASE WHEN rn % 2 = 0 THEN N'女' ELSE N'男' END,
           CASE rn % 5 WHEN 0 THEN '教授' WHEN 1 THEN '副教授' WHEN 2 THEN '讲师' ELSE '助教' END,
           'C00' + CAST(((rn - 1) % 5) + 1 AS VARCHAR(1)),
           't' + CAST(rn AS VARCHAR(4)) + '@univ.edu.cn'
    FROM 人
    WHERE rn <= 150;
END
GO
UPDATE c SET 院长工号 = x.工号
FROM dbo.学院 c
CROSS APPLY (SELECT TOP (1) 工号 FROM dbo.教师 t WHERE t.学院号 = c.学院号 ORDER BY 工号) x
WHERE c.院长工号 IS NULL;
GO

/* ---------- 班级 80（每专业 4 个年级） ---------- */
IF NOT EXISTS (SELECT 1 FROM dbo.班级)
INSERT dbo.班级(班号, 专业号, 年级, 班名, 辅导员工号)
SELECT CAST(y.年级 AS CHAR(4)) + m.专业号,
       m.专业号,
       y.年级,
       m.专业名 + CAST(y.年级 AS NVARCHAR(4)) + N'级1班',
       (SELECT TOP (1) 工号 FROM dbo.教师 t WHERE t.学院号 = m.学院号 ORDER BY 工号)
FROM dbo.专业 m
CROSS JOIN (VALUES (2023),(2024),(2025),(2026)) y(年级);
GO

/* ---------- 教务人员 ---------- */
IF NOT EXISTS (SELECT 1 FROM dbo.教务人员)
INSERT dbo.教务人员(教务号, 姓名, 部门, 职务, 邮箱) VALUES
('A0000001', N'王敏', N'教务处', '科长', 'wangmin@univ.edu.cn'),
('A0000002', N'系统管理员', N'信息中心', '管理员', 'admin@univ.edu.cn'),
('A0000003', N'陈静', N'审计处', '审计员', 'chenjing@univ.edu.cn');
GO

/* ---------- 课程 300（每学院 60） ---------- */
IF NOT EXISTS (SELECT 1 FROM dbo.课程)
BEGIN
    CREATE TABLE #课程模板 (学院号 CHAR(4), 序号 INT, 课程名 NVARCHAR(42));
    INSERT #课程模板(学院号, 序号, 课程名) VALUES
    ('C001',1,N'程序设计基础'),('C001',2,N'数据结构'),('C001',3,N'计算机组成原理'),('C001',4,N'操作系统'),
    ('C001',5,N'计算机网络'),('C001',6,N'数据库系统原理'),('C001',7,N'软件工程'),('C001',8,N'编译原理'),
    ('C001',9,N'算法设计与分析'),('C001',10,N'人工智能导论'),('C001',11,N'机器学习'),('C001',12,N'深度学习'),
    ('C001',13,N'网络安全'),('C001',14,N'分布式系统'),('C001',15,N'云计算技术'),('C001',16,N'嵌入式系统'),
    ('C001',17,N'计算机图形学'),('C001',18,N'自然语言处理'),('C001',19,N'软件测试'),('C001',20,N'人机交互'),
    ('C002',1,N'数学分析'),('C002',2,N'高等代数'),('C002',3,N'解析几何'),('C002',4,N'常微分方程'),
    ('C002',5,N'概率论与数理统计'),('C002',6,N'复变函数'),('C002',7,N'实变函数'),('C002',8,N'抽象代数'),
    ('C002',9,N'数值分析'),('C002',10,N'运筹学'),('C002',11,N'数学建模'),('C002',12,N'拓扑学'),
    ('C002',13,N'偏微分方程'),('C002',14,N'随机过程'),('C002',15,N'泛函分析'),('C002',16,N'组合数学'),
    ('C002',17,N'图论'),('C002',18,N'计算数学'),('C002',19,N'金融数学'),('C002',20,N'数据科学导论'),
    ('C003',1,N'力学'),('C003',2,N'热学'),('C003',3,N'电磁学'),('C003',4,N'光学'),
    ('C003',5,N'原子物理'),('C003',6,N'量子力学'),('C003',7,N'电动力学'),('C003',8,N'统计物理'),
    ('C003',9,N'固体物理'),('C003',10,N'半导体物理'),('C003',11,N'激光原理'),('C003',12,N'近代物理实验'),
    ('C003',13,N'理论力学'),('C003',14,N'天体物理'),('C003',15,N'粒子物理'),('C003',16,N'凝聚态物理'),
    ('C003',17,N'计算物理'),('C003',18,N'材料物理'),('C003',19,N'声学基础'),('C003',20,N'物理光学'),
    ('C004',1,N'综合英语'),('C004',2,N'英语听力'),('C004',3,N'英语口语'),('C004',4,N'英语阅读'),
    ('C004',5,N'英语写作'),('C004',6,N'翻译理论与实践'),('C004',7,N'语言学导论'),('C004',8,N'英美文学'),
    ('C004',9,N'跨文化交际'),('C004',10,N'商务英语'),('C004',11,N'口译基础'),('C004',12,N'英语语法'),
    ('C004',13,N'英语词汇学'),('C004',14,N'日语基础'),('C004',15,N'第二外语'),('C004',16,N'学术英语写作'),
    ('C004',17,N'英语国家概况'),('C004',18,N'语料库语言学'),('C004',19,N'同声传译'),('C004',20,N'英语教学法'),
    ('C005',1,N'管理学原理'),('C005',2,N'微观经济学'),('C005',3,N'宏观经济学'),('C005',4,N'会计学原理'),
    ('C005',5,N'财务管理'),('C005',6,N'市场营销学'),('C005',7,N'组织行为学'),('C005',8,N'运营管理'),
    ('C005',9,N'人力资源管理'),('C005',10,N'战略管理'),('C005',11,N'统计学'),('C005',12,N'计量经济学'),
    ('C005',13,N'国际贸易'),('C005',14,N'货币银行学'),('C005',15,N'投资学'),('C005',16,N'审计学'),
    ('C005',17,N'税法'),('C005',18,N'电子商务'),('C005',19,N'供应链管理'),('C005',20,N'创业管理');

    INSERT dbo.课程(课程号, 课程名, 学分, 学时, 课程性质, 开课学院号)
    SELECT CASE t.学院号 WHEN 'C001' THEN 'CS' WHEN 'C002' THEN 'MA' WHEN 'C003' THEN 'PH'
                         WHEN 'C004' THEN 'EN' ELSE 'BU' END
           + RIGHT('000000' + CAST(t.序号 + lv.lv * 20 AS VARCHAR(6)), 6),
           t.课程名 + CASE lv.lv WHEN 0 THEN N'' WHEN 1 THEN N'（进阶）' ELSE N'（实验）' END,
           CAST(2.0 + (t.序号 % 5) * 0.5 AS DECIMAL(3,1)),
           CAST(16 + (t.序号 % 4) * 8 AS SMALLINT),
           CASE WHEN t.序号 <= 10 THEN '必修' WHEN t.序号 <= 18 THEN '选修' ELSE '通识' END,
           t.学院号
    FROM #课程模板 t
    CROSS JOIN (VALUES (0),(1),(2)) lv(lv);
    DROP TABLE #课程模板;
END
GO

/* ---------- 学期 6 个 ---------- */
IF NOT EXISTS (SELECT 1 FROM dbo.学期)
INSERT dbo.学期(学期号, 学年, 学期序, 选课开始, 选课结束, 教学开始, 教学结束, 是否当前, 状态) VALUES
('2024-2025-1', '2024-2025', 1, '2024-08-01', '2024-09-15', '2024-09-01', '2025-01-15', 0, '已结束'),
('2024-2025-2', '2024-2025', 2, '2025-01-10', '2025-02-20', '2025-02-20', '2025-07-10', 0, '已结束'),
('2025-2026-1', '2025-2026', 1, '2025-08-01', '2025-09-15', '2025-09-01', '2026-01-15', 0, '已结束'),
('2025-2026-2', '2025-2026', 2, '2026-01-10', '2026-02-20', '2026-02-20', '2026-07-10', 0, '已结束'),
('2026-2027-1', '2026-2027', 1, '2026-11-01', '2027-01-15', '2026-09-01', '2027-01-20', 1, '进行中'),
('2026-2027-2', '2026-2027', 2, '2027-01-05', '2027-02-20', '2027-02-20', '2027-07-10', 0, '未开始');
GO

/* ---------- 培养方案（20 个专业 × 2026 级） ---------- */
IF NOT EXISTS (SELECT 1 FROM dbo.培养方案)
INSERT dbo.培养方案(专业号, 入学年级, 版本, 总学分, 状态, 生效日期)
SELECT 专业号, 2026, 1, 40.0, '生效', '2026-09-01' FROM dbo.专业;
GO
IF NOT EXISTS (SELECT 1 FROM dbo.培养方案课程)
INSERT dbo.培养方案课程(方案号, 课程号, 建议学期, 课程属性, 学分)
SELECT p.方案号, c.课程号,
       CAST(((rn - 1) % 8) + 1 AS TINYINT),
       CASE WHEN rn <= 8 THEN '必修' ELSE '选修' END,
       c.学分
FROM dbo.培养方案 p
CROSS APPLY (
    SELECT TOP (10) c2.课程号, c2.学分,
           ROW_NUMBER() OVER (ORDER BY c2.课程号) AS rn
    FROM dbo.课程 c2
    WHERE LEFT(c2.课程号, 2) = LEFT(p.专业号, 2) AND c2.是否开设 = 1
    ORDER BY c2.课程号
) c;
GO

/* ---------- 演示学生（10 名，供演示账号与首页） ---------- */
IF NOT EXISTS (SELECT 1 FROM dbo.学生)
INSERT dbo.学生(学号, 姓名, 性别, 籍贯, 出生日期, 班号, 入学年份, 学籍状态, 手机, 邮箱) VALUES
('2026001001', N'林舟', N'男', N'江苏南京', '2008-03-12', '2026CS0001', 2026, '在读', '13800001001', 'linzhou@stu.edu.cn'),
('2026001002', N'周奕', N'女', N'浙江杭州', '2008-07-05', '2026CS0001', 2026, '在读', '13800001002', 'zhouyi@stu.edu.cn'),
('2026001003', N'陈诺', N'女', N'山东济南', '2008-01-20', '2026CS0001', 2026, '在读', '13800001003', 'chennuo@stu.edu.cn'),
('2026001004', N'苏晴', N'女', N'四川成都', '2008-09-18', '2026CS0001', 2026, '在读', '13800001004', 'suqing@stu.edu.cn'),
('2026001005', N'顾言', N'男', N'湖北武汉', '2008-05-30', '2026CS0001', 2026, '在读', '13800001005', 'guyan@stu.edu.cn'),
('2026001006', N'沈星', N'女', N'福建厦门', '2008-11-02', '2026CS0001', 2026, '在读', '13800001006', 'shenxing@stu.edu.cn'),
('2026001007', N'许知', N'男', N'广东广州', '2008-02-14', '2026CS0001', 2026, '在读', '13800001007', 'xuzhi@stu.edu.cn'),
('2026001008', N'唐棠', N'女', N'湖南长沙', '2008-06-22', '2026CS0001', 2026, '在读', '13800001008', 'tangtang@stu.edu.cn'),
('2026001009', N'江屿', N'男', N'重庆',     '2008-04-08', '2026CS0001', 2026, '在读', '13800001009', 'jiangyu@stu.edu.cn'),
('2026001010', N'温然', N'女', N'陕西西安', '2008-12-01', '2026CS0001', 2026, '在读', '13800001010', 'wenran@stu.edu.cn');
GO

/* ---------- 演示账号（密码见 README） ---------- */
IF NOT EXISTS (SELECT 1 FROM dbo.账号)
BEGIN
    INSERT dbo.账号(用户名, 密码哈希, 哈希参数, 人员类型, 学号, 工号, 教务号, 状态, 密码更新时间) VALUES
    ('2026001001', '$argon2id$v=19$m=65536,t=3,p=4$OS4KZt5ZAmYhpH8vfnS9Uw$jAgkAmLLF8FVBXf+g6VxK9AF16v89zM/rj4NxMTrml0', 'argon2id', '学生', '2026001001', NULL, NULL, '正常', SYSDATETIME()),
    ('2026001002', '$argon2id$v=19$m=65536,t=3,p=4$OS4KZt5ZAmYhpH8vfnS9Uw$jAgkAmLLF8FVBXf+g6VxK9AF16v89zM/rj4NxMTrml0', 'argon2id', '学生', '2026001002', NULL, NULL, '正常', SYSDATETIME()),
    ('T0000001',   '$argon2id$v=19$m=65536,t=3,p=4$5xEya4jm7zJ8td24meUQJw$3PoEbTnPLLH/UFm/kLwZ9PjjMSP7iO//ORWl68jnjSU', 'argon2id', '教师', NULL, 'T0000001', NULL, '正常', SYSDATETIME()),
    ('A0000001',   '$argon2id$v=19$m=65536,t=3,p=4$8DwZKR/+sJYRkRNaSb0lVw$t6xWH1cKJeFETeoy5q1j+tfU/uHbsfC6xtQHHjFYQbk', 'argon2id', '教务', NULL, NULL, 'A0000001', '正常', SYSDATETIME()),
    ('R0000001',   '$argon2id$v=19$m=65536,t=3,p=4$vtyxxGHclSlFD3lbLdjSJA$RsyCzrUx2oqmNbMqgaVBj0gq+Gb3OWOiR0tnZ6pQIPA', 'argon2id', '教务', NULL, NULL, 'A0000003', '正常', SYSDATETIME()),
    ('admin',      '$argon2id$v=19$m=65536,t=3,p=4$14cy7VfBdEu2Z/vFweT8DQ$qYMTETUopLns6nQXoaooQzk6PxtBpYpvcKdED5KRR0I', 'argon2id', '教务', NULL, NULL, 'A0000002', '正常', SYSDATETIME());
END
GO
IF NOT EXISTS (SELECT 1 FROM dbo.账号角色)
BEGIN
    INSERT dbo.账号角色(账号号, 角色号, 范围类型, 范围值)
    SELECT a.账号号, r.角色号, 'SELF', a.学号
    FROM dbo.账号 a JOIN dbo.角色 r ON r.角色码 = 'student'
    WHERE a.用户名 IN ('2026001001', '2026001002');

    INSERT dbo.账号角色(账号号, 角色号, 范围类型, 范围值)
    SELECT a.账号号, r.角色号, 'SECTION', '0'
    FROM dbo.账号 a JOIN dbo.角色 r ON r.角色码 = 'ta'
    WHERE a.用户名 = '2026001002';

    INSERT dbo.账号角色(账号号, 角色号, 范围类型, 范围值)
    SELECT a.账号号, r.角色号, 'SELF', a.工号
    FROM dbo.账号 a JOIN dbo.角色 r ON r.角色码 = 'teacher'
    WHERE a.用户名 = 'T0000001';

    INSERT dbo.账号角色(账号号, 角色号, 范围类型, 范围值)
    SELECT a.账号号, r.角色号, 'GLOBAL', '0'
    FROM dbo.账号 a JOIN dbo.角色 r ON r.角色码 = 'affairs'
    WHERE a.用户名 = 'A0000001';

    INSERT dbo.账号角色(账号号, 角色号, 范围类型, 范围值)
    SELECT a.账号号, r.角色号, 'GLOBAL', '0'
    FROM dbo.账号 a JOIN dbo.角色 r ON r.角色码 = 'auditor'
    WHERE a.用户名 = 'R0000001';

    INSERT dbo.账号角色(账号号, 角色号, 范围类型, 范围值)
    SELECT a.账号号, r.角色号, 'GLOBAL', '0'
    FROM dbo.账号 a JOIN dbo.角色 r ON r.角色码 = 'sysadmin'
    WHERE a.用户名 = 'admin';
END
GO

/* 历史数据回填：已有有效助教任命的学生必须拥有 ta 角色；
   新授予的角色使旧会话失效，重新登录后按角色优先级进入助教视角。 */
DECLARE @NewTA TABLE (账号号 INT);
INSERT dbo.账号角色(账号号, 角色号, 范围类型, 范围值)
OUTPUT INSERTED.账号号 INTO @NewTA(账号号)
SELECT a.账号号, r.角色号, 'SECTION', '0'
FROM dbo.助教任命 ta
JOIN dbo.账号 a ON a.学号 = ta.学号
JOIN dbo.角色 r ON r.角色码 = 'ta'
WHERE ta.状态 = N'有效'
  AND NOT EXISTS (SELECT 1 FROM dbo.账号角色 ar
                  WHERE ar.账号号 = a.账号号 AND ar.角色号 = r.角色号);
UPDATE dbo.账号 SET 会话版本 = 会话版本 + 1
WHERE 账号号 IN (SELECT 账号号 FROM @NewTA);
GO

MERGE dbo.SchemaVersion AS t
USING (SELECT 8 AS 版本号, N'08_seed_base.sql' AS 脚本名) AS s
ON t.版本号 = s.版本号
WHEN NOT MATCHED THEN INSERT (版本号, 脚本名) VALUES (s.版本号, s.脚本名);
GO
