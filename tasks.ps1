param(
    [Parameter(Position = 0)]
    [string]$Command = "help"
)

$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
$Python = Join-Path $Root ".venv\Scripts\python.exe"
$Sqlcmd = "sqlcmd"

# 本机 SQL Server 共享内存连接；(local) 仅限本机，不暴露端口。
# 命名实例可通过 CM_SQL_SERVER 覆盖，例如 "(local)\SQLEXPRESS"。
$DbServer = if ($env:CM_SQL_SERVER) { $env:CM_SQL_SERVER } else { "(local)" }
$AuthArgs = @("-E")  # Windows 集成认证
$Database = "CourseMgr"

function Invoke-SqlFile([string]$Path) {
    Write-Host "==> $Path"
    & $Sqlcmd -S $DbServer @AuthArgs -C -b -I -f 65001 -i (Join-Path $Root $Path)
    if ($LASTEXITCODE -ne 0) { throw "SQL 脚本失败: $Path" }
}

function Invoke-SqlQuery([string]$Query) {
    & $Sqlcmd -S $DbServer @AuthArgs -C -b -Q $Query
    if ($LASTEXITCODE -ne 0) { throw "SQL 失败: $Query" }
}

function Wait-Sql {
    for ($i = 0; $i -lt 60; $i++) {
        & $Sqlcmd -S $DbServer @AuthArgs -C -Q "SELECT 1" *> $null
        if ($LASTEXITCODE -eq 0) { return }
        Start-Sleep -Seconds 2
    }
    throw "SQL Server 未就绪（$DbServer）。请确认 Windows 服务 MSSQLSERVER 已启动（Get-Service MSSQLSERVER）。"
}

function Initialize-Db {
    Wait-Sql
    $files = @(
        "db/00_database.sql", "db/01_tables.sql", "db/02_constraints_indexes.sql",
        "db/03_views.sql", "db/04_functions.sql",
        "db/05_procedures/01_auth.sql", "db/05_procedures/02_academic.sql",
        "db/05_procedures/03_enrollment.sql", "db/05_procedures/04_grade.sql",
        "db/05_procedures/06_stats_audit.sql", "db/05_procedures/07_recommend.sql",
        "db/05_procedures/08_transfer.sql",
        "db/06_triggers.sql", "db/07_security.sql", "db/08_seed_base.sql"
    )
    foreach ($file in $files) { Invoke-SqlFile $file }
    Write-Host "数据库初始化完成。下一步: .\tasks.cmd seed"
}

function Reset-Db {
    Invoke-SqlQuery "IF DB_ID('$Database') IS NOT NULL BEGIN ALTER DATABASE [$Database] SET SINGLE_USER WITH ROLLBACK IMMEDIATE; DROP DATABASE [$Database]; END"
    Initialize-Db
}

switch ($Command.ToLower()) {
    "db:init" { Initialize-Db }
    "db:reset" { Reset-Db }
    "db:smoke" {
        # 冒烟含 RLS 失败关闭检查，必须以受 RLS 约束的用户执行（sysadmin 绕过 RLS 会误报）；
        # 且需先 .\tasks.cmd seed（RLS 检查依赖已存在成绩行）。
        $smokeUser = if ($env:CM_SMOKE_USER) { $env:CM_SMOKE_USER } else { "app_svc" }
        $smokePass = if ($env:CM_SMOKE_PASSWORD) { $env:CM_SMOKE_PASSWORD } else { "AppSvc!2026" }
        & $Sqlcmd -S $DbServer -U $smokeUser -P $smokePass -C -b -I -f 65001 -i (Join-Path $Root "db/10_smoke_test.sql")
        if ($LASTEXITCODE -ne 0) { throw "SQL 脚本失败: db/10_smoke_test.sql（需先执行 seed）" }
    }
    "seed" {
        if (-not (Test-Path $Python)) { throw "找不到 .venv，请先运行 py -3.13 -m venv .venv 并安装依赖" }
        # 种子需要绕过 RLS：使用 Windows 集成认证（当前账号为 sysadmin）。
        & $Python (Join-Path $Root "scripts/seed_demo.py") --user trusted
        if ($LASTEXITCODE -ne 0) { throw "演示数据生成失败" }
    }
    "run" {
        if (-not (Test-Path $Python)) { throw "找不到 .venv" }
        & $Python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000
    }
    "test" {
        if (-not (Test-Path $Python)) { throw "找不到 .venv" }
        $env:PYTHONPATH = "backend"
        # 集成测试需要 sysadmin 直连（绕过 RLS/触发器前置检查），本机用集成认证。
        # 使用 CM_TEST_* 变量，避免覆盖应用进程读取的 CM_DB_*（应用连接走 .env）。
        $env:CM_TEST_DB_USER = "trusted"
        $env:CM_TEST_DB_PASSWORD = "trusted"
        & $Python -m pytest -q
    }
    "backup" {
        $dir = Join-Path $Root "data/backup"
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
        $file = Join-Path $dir ("CourseMgr_" + (Get-Date -Format "yyyyMMdd_HHmm") + ".bak")
        & $Sqlcmd -S $DbServer @AuthArgs -C -b -Q "BACKUP DATABASE [$Database] TO DISK=N'$file' WITH COMPRESSION, CHECKSUM"
        Write-Host "备份完成: $file"
    }
    default {
        @"
课程管理系统任务脚本

  .\tasks.ps1 db:init    初始化数据库（建库 + 23 表 + 视图/函数/过程/触发器 + 基础数据）
  .\tasks.ps1 db:reset   删除并重建数据库
  .\tasks.ps1 seed       生成演示数据（2000 学生 / 2 万选课 / 1.4 万成绩）
  .\tasks.ps1 db:smoke   数据库冒烟（约束、触发器、RLS、满员拒绝）
  .\tasks.ps1 run        启动 Web（0.0.0.0:8000）
  .\tasks.ps1 test       pytest
  .\tasks.ps1 backup     备份到 data/backup

数据库连接：本机 SQL Server（(local)，Windows 集成认证）。
初始化顺序：db:init -> seed -> run
"@
    }
}

exit 0
