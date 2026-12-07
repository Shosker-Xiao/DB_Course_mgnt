from __future__ import annotations

from fastapi.testclient import TestClient
from tests.conftest import login


def test_health(client: TestClient):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_unauthenticated_me(client: TestClient):
    client.cookies.clear()
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401


def test_student_login_and_pages(client: TestClient):
    data = login(client, "2026001001", "Student@2026")
    assert data["current_role"] == "student"
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["data"]["student_id"] == "2026001001"
    for path in ("/", "/student/courses", "/student/grades", "/student/plan",
                 "/student/recommend"):
        assert client.get(path).status_code == 200, path


def test_student_cannot_open_section(client: TestClient):
    login(client, "2026001001", "Student@2026")
    csrf = client.cookies.get("cm_csrf")
    response = client.post("/api/v1/sections", headers={"X-CSRF-Token": csrf}, json={
        "course_id": "CS000001", "semester_id": "2026-2027-1",
        "time": "1:1-2", "location": "测试", "capacity": 30,
    })
    assert response.status_code == 403
    assert response.json()["error"]["code"] == "AUTH_FORBIDDEN"


def test_teacher_cannot_read_other_section_roster(client: TestClient):
    login(client, "T0000001", "Teacher@2026")
    response = client.get("/api/v1/sections/801/roster")
    assert response.status_code == 403


def test_auditor_cannot_approve(client: TestClient):
    login(client, "R0000001", "Auditor@2026")
    csrf = client.cookies.get("cm_csrf")
    response = client.post("/api/v1/approvals/2/actions",
                           headers={"X-CSRF-Token": csrf},
                           json={"action": "approve", "comment": "x"})
    assert response.status_code == 403


def test_affairs_cannot_view_audit(client: TestClient):
    login(client, "A0000001", "Affairs@2026")
    assert client.get("/api/v1/audit/logs").status_code == 403


def test_sections_pagination(client: TestClient):
    login(client, "2026001001", "Student@2026")
    response = client.get("/api/v1/sections", params={"page": 1, "page_size": 5})
    assert response.status_code == 200
    body = response.json()
    assert len(body["data"]) <= 5
    assert body["meta"]["page"] == 1
    assert body["meta"]["total"] >= 1


def test_nlq_query(client: TestClient):
    login(client, "2026001001", "Student@2026")
    csrf = client.cookies.get("cm_csrf")
    response = client.post("/api/v1/nlq/query", headers={"X-CSRF-Token": csrf},
                           json={"text": "我周三有哪些课"})
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["intent"] == "my_schedule"
    assert data["columns"]
