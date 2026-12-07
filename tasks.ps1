param(
    [Parameter(Position = 0)]
    [string]$Command = "help"
)

$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot
$Python = Join-Path $Root ".venv\Scripts\python.exe"
$Sqlcmd = "sqlcmd"
$DbServer = "localhost,14330"
$DbUser = "sa"
$DbPassword = "CourseMgr!2026"
$Database = "CourseMgr"

function Invoke-SqlFile([string]$Path) {
    Write-Host "==> $Path"
    & $Sqlcmd -S $DbServer -U $DbUser -P $DbPassword -C -b -I -f 65001 -i (Join-Path $Root $Path)
    if ($LASTEXITCODE -ne 0) { throw "SQL 脚本失败: $Path" }
}

function Wait-Sql {
    for ($i = 0; $i -lt 60; $i++) {
        & $Sqlcmd -S $DbServer -U $DbUser -P $DbPassword -C -Q "SELECT 1" *> $null
        if ($LASTEXITCODE -eq 0) { return }
        Start-Sleep -Seconds 2
    }
    throw "SQL Server 未就绪，请检查 Docker 容器 coursemgr-sql"
}

function Initialize-Db {
    & docker compose -f (Join-Path $Root "deploy/docker-compose.yml") up -d
    Wait-Sql
    $files = @(
        "db/00_database.sql", "db/01_tables.sql", "db/02_constraints_indexes.sql",
        "db/03_views.sql", "db/04_functions.sql",
        "db/05_procedures/01_auth.sql", "db/05_procedures/02_academic.sql",
        "db/05_procedures/03_enrollment.sql", "db/05_procedures/04_grade.sql",
        "db/05_procedures/06_stats_audit.sql", "db/05_procedures/07_recommend.sql",
        "db/06_triggers.sql", "db/07_security.sql", "db/08_seed_base.sql"
    )
    foreach ($file in $files) { Invoke-SqlFile $file }
    Write-Host "数据库初始化完成。下一步: .\tasks.cmd seed"
}

function Reset-Db {
    & $Sqlcmd -S $DbServer -U $DbUser -P $DbPassword -C -b -Q "IF DB_ID('$Database') IS NOT NULL BEGIN ALTER DATABASE [$Database] SET SINGLE_USER WITH ROLLBACK IMMEDIATE; DROP DATABASE [$Database]; END"
    if ($LASTEXITCODE -ne 0) { throw "删除数据库失败" }
    Initialize-Db
}

switch ($Command.ToLower()) {
    "db:init" { Initialize-Db }
    "db:reset" { Reset-Db }
    "db:smoke" { Invoke-SqlFile "db/10_smoke_test.sql" }
    "seed" {
        if (-not (Test-Path $Python)) { throw "找不到 .venv，请先运行 py -3.13 -m venv .venv 并安装依赖" }
        & $Python (Join-Path $Root "scripts/seed_demo.py")
        if ($LASTEXITCODE -ne 0) { throw "演示数据生成失败" }
    }
    "run" {
        if (-not (Test-Path $Python)) { throw "找不到 .venv" }
        & $Python -m uvicorn app.main:app --app-dir backend --host 0.0.0.0 --port 8000
    }
    "test" {
        $env:PYTHONPATH = "backend"
        & $Python -m pytest -q
    }
    "backup" {
        $dir = Join-Path $Root "data/backup"
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
        $file = Join-Path $dir ("CourseMgr_" + (Get-Date -Format "yyyyMMdd_HHmm") + ".bak")
        & $Sqlcmd -S $DbServer -U $DbUser -P $DbPassword -C -b -Q "BACKUP DATABASE [$Database] TO DISK=N'$file' WITH COMPRESSION, CHECKSUM"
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

初始化顺序：db:init -> seed -> run
"@
    }
}

exit 0
