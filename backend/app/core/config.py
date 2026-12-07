from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

APP_DIR = Path(__file__).resolve().parent.parent          # backend/app
BASE_DIR = APP_DIR.parent.parent                         # course-mgmt/


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="CM_",
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "课程管理系统"
    debug: bool = False
    secret_key: str
    session_ttl_minutes: int = 480
    cookie_secure: bool = False
    cookie_domain: str | None = None

    db_host: str = "localhost,14330"
    db_name: str = "CourseMgr"
    db_user: str = "app_svc"
    db_password: str = "AppSvc!2026"
    db_driver: str = "ODBC Driver 18 for SQL Server"
    db_encrypt: bool = True
    db_trust_cert: bool = True
    db_pool_size: int = 10
    db_pool_timeout: int = 10

    password_min_len: int = 10
    login_max_fail: int = 5
    login_lock_minutes: int = 15
    rate_limit_per_minute: int = 60

    search_backend: str = "like"
    nlq_engine: str = "rule"
    llm_base_url: str = "http://127.0.0.1:11434"
    llm_model: str = "qwen2.5:3b-instruct"
    llm_timeout_seconds: int = 8

    import_max_rows: int = 5000
    import_max_bytes: int = 10 * 1024 * 1024


settings = Settings()  # type: ignore[call-arg]
