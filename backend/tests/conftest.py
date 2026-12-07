from __future__ import annotations

import os

import pyodbc
import pytest
from app.main import app
from fastapi.testclient import TestClient


def conn_string(database: str = "CourseMgr") -> str:
    return (
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={os.getenv('CM_DB_HOST', 'localhost,14330')};DATABASE={database};"
        f"UID={os.getenv('CM_DB_USER', 'sa')};PWD={os.getenv('CM_DB_PASSWORD', 'CourseMgr!2026')};"
        "Encrypt=yes;TrustServerCertificate=yes;MARS_Connection=no;"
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
