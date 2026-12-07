from __future__ import annotations

from urllib.parse import quote_plus

from sqlalchemy import create_engine

from app.core.config import settings

CONN = (
    f"DRIVER={{{settings.db_driver}}};SERVER={settings.db_host};"
    f"DATABASE={settings.db_name};UID={settings.db_user};PWD={settings.db_password};"
    f"Encrypt={'yes' if settings.db_encrypt else 'no'};"
    f"TrustServerCertificate={'yes' if settings.db_trust_cert else 'no'};"
    "MARS_Connection=no;"
)

engine = create_engine(
    "mssql+pyodbc:///?odbc_connect=" + quote_plus(CONN),
    pool_size=settings.db_pool_size,
    max_overflow=5,
    pool_timeout=settings.db_pool_timeout,
    pool_pre_ping=True,
    fast_executemany=True,
)


def check_database() -> None:
    with engine.connect() as conn:
        conn.exec_driver_sql("SELECT 1")
