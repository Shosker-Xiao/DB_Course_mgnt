from __future__ import annotations

import os

import pyodbc
import pytest
from app.main import app
from fastapi.testclient import TestClient


def _env(key: str, default: str) -> str:
    """读取环境变量；未设置才用默认值（空字符串=Windows 集成认证）。"""
    val = os.getenv(key)
    return default if val is None else val


def _flag(value: str, default: bool) -> bool:
    return value.lower() in ("1", "true", "yes", "on") if value else default


def conn_string(database: str = "CourseMgr") -> str:
    # 测试直连优先用 CM_TEST_* 变量（由 tasks.cmd test 设置），
    # 避免污染应用进程读取的 CM_DB_* 配置（应用连接走 .env）。
    server = _env("CM_TEST_DB_HOST", _env("CM_DB_HOST", "(local)"))
    user = _env("CM_TEST_DB_USER", _env("CM_DB_USER", "sa"))
    password = _env("CM_TEST_DB_PASSWORD", _env("CM_DB_PASSWORD", "CourseMgr!2026"))
    driver = _env("CM_DB_DRIVER", "ODBC Driver 18 for SQL Server")
    encrypt = _flag(_env("CM_DB_ENCRYPT", "false"), False)
    trust = _flag(_env("CM_DB_TRUST_CERT", "true"), True)
    # 用户名传空或 trusted/windows 表示使用 Windows 集成认证（sysadmin 可绕过 RLS）
    auth = f"UID={user};PWD={password};" if user and user.lower() not in ("trusted", "windows") else "Trusted_Connection=yes;"
    return (
        f"DRIVER={{{driver}}};SERVER={server};DATABASE={database};{auth}"
        f"Encrypt={'yes' if encrypt else 'no'};TrustServerCertificate={'yes' if trust else 'no'};"
        "MARS_Connection=no;"
    )


@pytest.fixture(scope="session")
def client() -> TestClient:
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def db():
    conn = pyodbc.connect(conn_string(), autocommit=False)
    try:
        yield conn
    finally:
        try:
            conn.rollback()
        finally:
            conn.close()


@pytest.fixture()
def sa_conn():
    conn = pyodbc.connect(conn_string("CourseMgr"), autocommit=True)
    try:
        yield conn
    finally:
        conn.close()


def login(client: TestClient, username: str, password: str) -> dict:
    response = client.post("/api/v1/auth/login",
                           json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return response.json()["data"]
