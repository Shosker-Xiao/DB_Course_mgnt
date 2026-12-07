from __future__ import annotations

import pytest
from app.core.errors import AppError
from app.core.security import (
    csrf_for,
    hash_password,
    issue_session,
    read_session,
    validate_password_strength,
    verify_csrf,
    verify_password,
)


def test_password_hash_and_verify():
    hashed = hash_password("Student@2026")
    assert hashed.startswith("$argon2id$")
    assert verify_password(hashed, "Student@2026")
    assert not verify_password(hashed, "wrong-password")


def test_session_roundtrip_and_tamper():
    token = issue_session(1001, "student", 3)
    data = read_session(token)
    assert data == {"aid": 1001, "role": "student", "ver": 3}
    with pytest.raises(AppError):
        read_session(token + "x")


def test_csrf():
    token = issue_session(7, "teacher", 1)
    value = csrf_for(token)
    assert verify_csrf(token, value)
    assert not verify_csrf(token, value[:-1] + ("0" if value[-1] != "0" else "1"))


def test_password_policy():
    with pytest.raises(AppError):
        validate_password_strength("short", "alice")
    with pytest.raises(AppError):
        validate_password_strength("allletters", "alice")
    with pytest.raises(AppError):
        validate_password_strength("alice12345", "alice12345")
    validate_password_strength("GoodPass#2026", "alice")
