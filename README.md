# 课程管理系统（CourseMgr）

《数据库系统原理》课程设计 · **后端到前端** 的完整工程实现。系统以 SQL Server 2025 为唯一事实源，用存储过程承担写路径与并发控制，FastAPI + Jinja2 + HTMX 提供服务端渲染页面，覆盖选课、开课审批、成绩链路、培养方案、统计、检索、推荐与审计。

> 方案依据：`../课程管理系统_工程实现方案.docx`（v2.0，2026-12）。
> 本仓库是**可运行实现**，不是伪代码；数据库对象、接口、页面、测试均已在本机跑通。

---

## 1. 10 分钟跑通

### 1.1 前置条件

| 组件 | 本机实际使用 | 说明 |
|---|---|---|
| Windows | Windows 11 + PowerShell 5.1 | 应用运行在 Windows |
| SQL Server | 2025 Developer（Windows 服务 `MSSQLSERVER`） | 混合认证，应用经共享内存 `(local)` 连接 |
| Python | 3.13.x（`.venv`） | 方案写 3.12，3.13 兼容 |
| ODBC | ODBC Driver 18 for SQL Server | Windows 已安装 |

> 数据库默认使用**本机 SQL Server 服务**（共享内存连接，`(local)` 仅限本机进程访问，不暴露端口）。

### 1.2 Python 环境

```powershell
py -3.13 -m venv .venv        # 或 C:\Users\<你>\miniconda3\python.exe -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
copy .env.example .env
# 编辑 .env，至少设置 CM_SECRET_KEY（64 字节随机串）
```

> Windows 默认禁止运行未签名的 `.ps1`。本仓库提供 `tasks.cmd` 包装器（自动用
> `-ExecutionPolicy Bypass` 调用 `tasks.ps1`），下面的命令统一使用 `tasks.cmd`。
> 也可以直接执行：`powershell -ExecutionPolicy Bypass -File tasks.ps1 db:init`。

### 1.3 启动数据库

确认 Windows 服务 `MSSQLSERVER` 处于运行状态（本机已配置为自动启动）：

```powershell
Get-Service MSSQLSERVER
```

`tasks.ps1` 用 Windows 集成认证（当前 Windows 账号是本机 SQL Server 的 sysadmin）执行建库与种子；
应用用 `app_svc` 登录（`07_security.sql` 创建，密码 `AppSvc!2026`，受 RLS/最小权限约束）。

### 1.4 初始化数据库

```powershell
.\tasks.cmd db:init
```

执行顺序：`00_database` → `01_tables`（23 表）→ `02_constraints_indexes` → `03_views`（8）→ `04_functions`（8）→ `05_procedures/*`（25 个过程）→ `06_triggers`（7）→ `07_security`（登录、角色、RLS）→ `08_seed_base`（5 学院 / 20 专业 / 80 班 / 150 教师 / 300 课程 / 6 学期 / 6 演示账号）。

### 1.5 生成演示数据

```powershell
.\tasks.cmd seed
```

生成约 **2000 学生、1000 教学班、20000 选课、14499 成绩**，并把 4 类审批都做成待办/历史样例。
种子以 Windows 集成认证执行（sysadmin 可绕过 RLS 直接写成绩）。

### 1.6 启动 Web

```powershell
.\tasks.cmd run
```

浏览器访问 <http://127.0.0.1:8000>。

### 1.7 演示账号

| 角色 | 用户名 | 密码 | 说明 |
|---|---|---|---|
| 学生 | `2026001001` | `Student@2026` | 林舟；有已发布成绩、当前选课、推荐 |
| 助教 | `2026001002` | `Student@2026` | 周奕；学生 + 助教双角色，默认以助教身份登录，可在个人中心切换为学生 |
| 教师 | `T0000001` | `Teacher@2026` | 张伟；含数据库系统原理/数据结构/操作系统等教学班 |
| 教务 | `A0000001` | `Affairs@2026` | 王敏；审批、课程、学期、统计、导入 |
| 审计 | `R0000001` | `Auditor@2026` | 陈静；只读审计日志与统计 |
| 管理员 | `admin` | `Admin@2026` | 账号审核、角色分配 |

> 连续输错 5 次锁定 15 分钟；密码修改后会话版本 +1，其他会话立即失效。

---

## 2. 功能地图

| 能力 | 页面 | 接口 | 数据库对象 |
|---|---|---|---|
| 登录 / 会话 / CSRF | `/login` | `POST /api/v1/auth/login` 等 | `sp_Login`、`sp_LoginResult`、登录日志 |
| 选课 / 退课 | `/student/courses`、`/student/schedule` | `POST/DELETE /enrollments` | `sp_SelectCourse`、`sp_DropCourse`、座位触发器 |
| 开课申请 → 审批 | `/teacher/sections`、`/affairs/approvals` | `POST /sections`、`POST /approvals/{id}/actions` | `sp_OpenSection`、`sp_Approve` |
| 成绩录入 → 教师审核 → 教务发布 | `/teacher/sections/{id}/scores` | `/sections/{id}/scores/*` | `sp_SaveScore`、`sp_ReviewScore*`、`sp_PublishScore`、状态机触发器 |
| 成绩更正 | 审批中心 | `POST /scores/{eid}/corrections` | `sp_RequestScoreCorrection`、`sp_Approve` |
| 我的成绩 / 绩点 | `/student/grades` | `GET /me/grades` | `vw_StudentTranscript`、`fn_StudentGPA` |
| 培养方案完成度 | `/student/plan` | `GET /me/plan` | `vw_MyPlanProgress`、`fn_PlanProgress` |
| 统计 / 钻取 / 导出 | `/stats/*` | `GET /stats/*`、`POST /stats/exports` | `vw_CourseStats`、`sp_StatsCourse`、`sp_StatsCollege` |
| 全局检索 / 对比 | `/search` | `GET /search`、`/search/compare` | `sp_SearchCourse` |
| 自然语言查询 | `/assistant` | `POST /nlq/query` | 规则解析 → DSL → 固定服务 |
| 推荐 | `/student/recommend` | `GET /me/recommendations` | `sp_RecommendCourses` |
| 学生导入 / 导出（Excel） | `/affairs/students` | `POST /imports/students`、`GET /exports/*` | `sp_ImportStudents`、openpyxl |
| 课程导入 / 导出（XML） | `/affairs/courses` | `POST /imports/courses`、`GET /exports/courses` | `sp_ImportCourses`、lxml |
| 审计（操作日志 / 登录日志 / 统计） | `/audit/logs`、`/audit/login-logs`、`/audit/stats` | `GET /audit/logs`、`GET /audit/login-logs`、`GET /audit/stats` | `sp_AuditQuery`、`vw_AuditTrail`、触发器 |
| 账号 / 角色 | `/admin/users`、`/admin/roles` | `/admin/*` | 账号、角色、权限表 |

---

## 3. 项目结构

```text
course-mgmt/
├─ README.md
├─ pyproject.toml / .python-version / .env.example / .gitignore
├─ tasks.ps1 / tasks.cmd            # db:init / db:reset / seed / db:smoke / run / test / backup
├─ .env                            # 本机配置（不提交）
├─ backend/
│  ├─ app/
│  │  ├─ main.py                    # 应用组装、异常、审计中间件、健康检查
│  │  ├─ pages.py                   # 服务端页面路由（HTMX）
│  │  ├─ web.py                     # Jinja 环境与上下文
│  │  ├─ core/                       # config/security/permissions/errors/logging/pagination/ratelimit/deps
│  │  ├─ db/                         # engine/uow/procs/views/identity/audit_writer
│  │  ├─ modules/                    # 13 个业务包：auth academic plan enrollment grade
│  │  │                                approval ta statistics recommend search nlq transfer audit
│  │  ├─ templates/                  # base + 登录/首页/学生/教师/教务/统计/审计/管理/助手
│  │  └─ static/                     # Bootstrap 5.3 / HTMX 2 / ECharts 5 / 本地字体 + 自定义 CSS/JS
│  └─ tests/
│     ├─ unit/                       # 解析器、密码/会话/CSRF
│     ├─ api/                        # 登录、权限矩阵、分页、NLQ
│     ├─ integration/                # RLS、CHECK、四眼原则、成绩锁定
│     └─ concurrency/                # 选课不超卖
├─ db/
│  ├─ 00_database.sql … 07_security.sql
│  ├─ 05_procedures/01_auth.sql … 08_transfer.sql
│  ├─ 08_seed_base.sql
│  ├─ 10_smoke_test.sql
│  └─ rollback/
├─ scripts/
│  ├─ seed_demo.py                  # 演示数据（可重复执行）
│  ├─ smoke_http.py                 # 6 角色 HTTP 冒烟
│  ├─ bootstrap.ps1
│  └─ eval_nlq.py                   # 规则解析评测（可选）
├─ data/
│  ├─ samples/                      # 导入模板（students.xlsx / courses.xml）
│  └─ eval/nlq_cases.json
├─ docs/
│  ├─ 00-项目总览与交接说明.md
│  ├─ 02-接口说明.md
│  ├─ 03-数据库对象手册.md
│  ├─ 04-测试与评测说明.md
│  ├─ 05-交付清单.md
│  ├─ 06-界面设计说明.md
│  ├─ 07-角色责任划分.md
│  ├─ images/                    # 最终版界面截图
│  └─ adr/
```

---

## 4. 架构要点

- **写路径走存储过程**：选课、退课、开课、审批、成绩保存/审核/发布/更正、导入都在 `db/05_procedures`，过程内部 `XACT_ABORT + 事务 + 行锁`；`sp_SelectCourse` 先锁学生行再锁教学班行（`UPDLOCK, HOLDLOCK`），既防止超卖，也让同一学生的并发选课串行化以避免时间冲突漏检。
- **不用 ORM 建表**：表结构唯一事实源是 `db/*.sql`；SQLAlchemy Core 只负责连接池、参数化查询与调用过程。
- **RBAC + 数据域 + RLS**：登录后按角色装配权限点；service 入口做 `require(perm)` 与 `ScopeResolver`（SELF/SECTION/COLLEGE/GLOBAL）；`成绩` 表启用行级安全，未设置 `SESSION_CONTEXT` 时查询返回空（失败关闭）。
- **服务端渲染 + HTMX**：无构建链、静态资源全部本地化；页面即接口调试入口；表格、分页、审批、成绩行内编辑都用 HTMX 局部更新。
- **统一列表协议**：`page/page_size/sort/order`，排序字段白名单，响应 `{"data": [...], "meta": {...}}`；排序不拼接用户输入。
- **双写日志**：文件日志（`logs/app.log`，按天切割）+ 数据库 `操作日志`（HTTP 审计中间件 + 成绩触发器）；登录日志由 `sp_Login/sp_LoginResult` 写。
- **NLQ 不把安全押在模型上**：规则解析 → JSON DSL → 白名单 Schema → 固定服务执行；LLM 模式预留配置，默认关闭。
- **可解释推荐**：方案缺口 40% + 协同 30% + 内容 15% + 热度 15%，硬过滤已修/已选/冲突/满员，学院多样性最多 2 门。

---

## 5. 测试与验收

```powershell
.\tasks.cmd seed
.\tasks.cmd db:smoke        # 对象数量、函数、CHECK、触发器、RLS、满员拒绝（需先 seed，以 app_svc 执行）
.\tasks.cmd test            # pytest（50 条：单元/API/集成/并发/页面回归）
python scripts\smoke_http.py  # 6 角色页面与接口冒烟（需先 run）
```

本机实测结果：

- `10_smoke_test.sql`：**全部通过**（23 表 / 8 视图 / 8+ 函数 / 25 过程 / 7 触发器；RLS 失败关闭；CHECK、四眼、成绩锁定、满员拒绝均生效）。
- `pytest`：**50 passed**（含并发选课：两个学生抢 1 个名额，恰好 1 成功、1 个 `ENROLL_FULL`，`已选人数=1`；并覆盖已发布成绩绩点锁定、特殊选课幂等重试与驳回后重新申请、成绩汇总、页面回归和表单校验）。
- `scripts/smoke_http.py`：**0 failures**（学生/助教/教师/教务/审计/管理员全部主要页面与接口 200）。
- NLQ 规则引擎：8 类意图、示例问法均返回正确意图；低置信度返回候选意图。

详细说明见 [`docs/04-测试与评测说明.md`](docs/04-测试与评测说明.md)。

---

## 6. 配置

复制 `.env.example` 为 `.env`，至少修改：

```ini
CM_SECRET_KEY=<64 字节随机串>
CM_DB_PASSWORD=AppSvc!2026
```

| 键 | 默认 | 说明 |
|---|---|---|
| `CM_SECRET_KEY` | 无（必填） | 会话签名密钥 |
| `CM_DB_HOST` | `(local)` | 本机 SQL Server 共享内存 |
| `CM_DB_USER` / `CM_DB_PASSWORD` | `app_svc` / `AppSvc!2026` | 应用登录 |
| `CM_DB_ENCRYPT` / `CM_DB_TRUST_CERT` | `false` / `true` | 共享内存连接无需加密 |
| `CM_SESSION_TTL_MINUTES` | `480` | 会话有效期 |
| `CM_COOKIE_SECURE` | `false` | HTTPS 时置 `true` |
| `CM_NLQ_ENGINE` | `rule` | `rule` / `llm`（预留） |
| `CM_IMPORT_MAX_ROWS` / `CM_IMPORT_MAX_BYTES` | `5000` / `10485760` | 导入上限 |

---

## 7. 实现范围与已知差异

为如实反映交付物，列出与方案文档的差异与原因：

1. **数据库运行方式**：直接使用本机 Windows 服务 `MSSQLSERVER`（SQL Server 2025 Developer，混合认证）。应用与脚本经**共享内存** `(local)` 连接，无网络端口暴露、无证书配置。初始化/种子用 Windows 集成认证（sysadmin），应用登录用 `app_svc`（受 RLS 与最小权限约束）。
2. **演示数据**：`09_seed_demo.sql` 改为 `scripts/seed_demo.py`（pyodbc 批量生成，支持 `--students/--enrollments` 参数与重复执行），规模与方案一致；`08_seed_base.sql` 仍为纯 SQL。
3. **过程数量为 25**：在方案 22 个基础上增加 `sp_LoginResult`（应用层 argon2 校验后回写失败次数/锁定）、`sp_SubmitScores`（批量提交教师审核）与 `sp_ImportCourses`（课程 XML 导入，行级校验 + upsert + 错误报告）；`sp_AssignTA` 归入成绩文件。
4. **学生/课程导入用 JSON 行数组**：pyodbc 对表值参数（TVP）支持有限，`sp_ImportStudents`/`sp_ImportCourses` 入参改为 `@RowsJson/@CoursesJson NVARCHAR(MAX)`；逐行校验、有效行 upsert、错误行报告，业务语义不变。
5. **`app_svc` 权限**：为保证课程/学期/教学班等通用 CRUD 可用，授予 `db_datareader/db_datawriter + EXECUTE`；同时建立 `db_student/db_teacher/db_ta/db_affairs/db_auditor` 外模式角色，演示视图列裁剪与最小权限。RLS 对 `成绩` 生效，应用每个请求设置会话上下文。
6. **LLM 助手**：配置项与降级路径保留，默认 `rule`；未接入本地 Ollama 时不影响任何功能。
7. **统计/推荐导出**：Word/Excel 实时生成，未做 ECharts 截图嵌入 Word（方案标注为可选）。
8. **教学班草稿状态**：`草稿` 仅作为数据库预留状态，正常开课申请直接进入“待审批”；演示数据不再为“未开始”学期生成草稿教学班。

---

## 8. 常见环境问题（排查）

### 8.1 `db:init` 报“找不到或无法访问服务器 / 登录失败”

按顺序排查：

```powershell
# 1) 确认本机 SQL Server 服务在运行
Get-Service MSSQLSERVER
# 2) 确认共享内存可用（集成认证）
sqlcmd -S (local) -E -C -Q "SELECT 1"
# 3) 确认当前 Windows 账号是 sysadmin（db:init/seed 需要）
sqlcmd -S (local) -E -C -Q "SELECT IS_SRVROLEMEMBER('sysadmin')"
```

- 服务未启动：`services.msc` 里启动 `SQL Server (MSSQLSERVER)`，或管理员下 `net start MSSQLSERVER`。
- 不是 sysadmin：用 SSMS 以 sysadmin 登录，执行 `ALTER SERVER ROLE sysadmin ADD MEMBER [你的域名\用户名]`。
- 若机器上只有命名实例（如 `MSSQLSERVER` 之外），可设置 `$env:CM_SQL_SERVER='(local)\实例名'` 后重试。

### 8.2 `tasks.ps1` 被系统禁止运行

Windows 默认执行策略会拦截未签名 `.ps1`。使用包装器：

```powershell
.\tasks.cmd db:init
```

或：

```powershell
powershell -ExecutionPolicy Bypass -File tasks.ps1 db:init
```

### 8.3 8000 端口被占用

```powershell
Get-NetTCPConnection -LocalPort 8000 -State Listen
```

换端口启动：

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8010
```

### 8.4 `.venv` 是别人机器拷来的，`python.exe` 打不开

`.venv` 里的 `pyvenv.cfg` 指向原机器的 Python 路径，直接拷贝会失效。用本机 Python 重建：

```powershell
Remove-Item -Recurse -Force .venv
py -3.13 -m venv .venv                    # 或 C:\Users\<你>\miniconda3\python.exe -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"
```

### 8.5 SQL Server 服务启动

```powershell
Get-Service MSSQLSERVER
# 管理员 PowerShell：
Start-Service MSSQLSERVER
```

服务启动后重新执行 `.\tasks.cmd db:init`。

---

## 9. 文档索引

- [项目总览与交接说明](docs/00-项目总览与交接说明.md)（架构、功能、验收、交接、答辩与迭代指南）
- [接口说明](docs/02-接口说明.md)（含端点表、示例、错误码）
- [数据库对象手册](docs/03-数据库对象手册.md)（23 表 / 8 视图 / 8 函数 / 25 过程 / 7 触发器）
- [测试与评测说明](docs/04-测试与评测说明.md)
- [交付清单](docs/05-交付清单.md)
- [界面设计说明](docs/06-界面设计说明.md)
- [角色责任划分](docs/07-角色责任划分.md)
- [ADR：不用 ORM](docs/adr/0001-no-orm.md) · [HTMX 而非 SPA](docs/adr/0002-htmx-over-spa.md) · [模糊查询 DSL](docs/adr/0003-dsl-for-fuzzy-query.md)
