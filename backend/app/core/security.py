from __future__ import annotations

import hashlib
import hmac
import secrets
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from itsdangerous import BadSignature, SignatureExpired, URLSafeTimedSerializer

from app.core.config import settings
from app.core.errors import AppError

_hasher = PasswordHasher(time_cost=3, memory_cost=65536, parallelism=4)
_serializer = URLSafeTimedSerializer(settings.secret_key, salt="cm-session")
COOKIE_NAME = "cm_session"
CSRF_COOKIE = "cm_csrf"


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def needs_rehash(password_hash: str) -> bool:
    try:
        return _hasher.check_needs_rehash(password_hash)
    except InvalidHashError:
        return True


def validate_password_strength(password: str, username: str) -> None:
    if len(password) < settings.password_min_len:
        raise AppError("VALIDATION_ERROR", 422, f"密码至少 {settings.password_min_len} 位",
                       {"fields": {"password": "长度不足"}})
    if not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
        raise AppError("VALIDATION_ERROR", 422, "密码必须同时包含字母与数字",
                       {"fields": {"password": "需含字母与数字"}})
    if password.lower() == username.lower():
        raise AppError("VALIDATION_ERROR", 422, "密码不能与用户名相同",
                       {"fields": {"password": "不能与用户名相同"}})


def issue_session(account_id: int, role: str, session_version: int) -> str:
    return _serializer.dumps({"aid": account_id, "role": role, "ver": session_version})


def read_session(token: str) -> dict[str, Any]:
    try:
        return _serializer.loads(token, max_age=settings.session_ttl_minutes * 60)
    except SignatureExpired as exc:
        raise AppError("AUTH_EXPIRED", 401, "会话已过期，请重新登录") from exc
    except BadSignature as exc:
        raise AppError("AUTH_INVALID", 401, "会话无效") from exc


def csrf_for(token: str) -> str:
    return hmac.new(settings.secret_key.encode(), token.encode(), hashlib.sha256).hexdigest()


def verify_csrf(token: str, provided: str | None) -> bool:
    if not provided:
        return False
    return hmac.compare_digest(csrf_for(token), provided)


def new_nonce() -> str:
    return secrets.token_hex(16)
