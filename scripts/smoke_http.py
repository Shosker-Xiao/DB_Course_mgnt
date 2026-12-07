"""HTTP 冒烟：登录 6 个角色，逐个访问主要页面与接口。"""
from __future__ import annotations

import sys

import httpx

BASE = "http://127.0.0.1:8000"
ACCOUNTS = {
    "student": ("2026001001", "Student@2026"),
    "ta": ("2026001002", "Student@2026"),
    "teacher": ("T0000001", "Teacher@2026"),
    "affairs": ("A0000001", "Affairs@2026"),
    "auditor": ("R0000001", "Auditor@2026"),
    "admin": ("admin", "Admin@2026"),
}
PATHS = {
    "student": ["/", "/student/courses", "/student/schedule", "/student/grades",
                "/student/plan", "/student/recommend", "/search", "/assistant", "/profile",
                "/api/v1/me/grades", "/api/v1/me/plan", "/api/v1/me/enrollments",
                "/api/v1/me/recommendations", "/api/v1/sections"],
    "ta": ["/", "/teacher/sections", "/teacher/sections/866", "/api/v1/me/ta-sections",
           "/api/v1/sections"],
    "teacher": ["/", "/teacher/sections", "/teacher/sections/866",
                "/teacher/sections/866/scores", "/affairs/approvals",
                "/api/v1/sections", "/api/v1/sections/866/scores", "/api/v1/approvals"],
    "affairs": ["/", "/affairs/approvals", "/affairs/courses", "/affairs/sections",
                "/affairs/semesters", "/affairs/students", "/affairs/plans",
                "/stats/courses", "/stats/colleges", "/stats/teachers",
                "/api/v1/approvals", "/api/v1/stats/courses", "/api/v1/stats/overview",
                "/api/v1/courses", "/api/v1/students", "/api/v1/plans"],
    "auditor": ["/", "/audit/logs", "/audit/stats", "/api/v1/audit/logs",
                "/api/v1/audit/stats", "/api/v1/stats/courses"],
    "admin": ["/", "/admin/users", "/admin/roles", "/api/v1/admin/users",
              "/api/v1/admin/roles"],
}


def main() -> int:
    failures = 0
    for role, (username, password) in ACCOUNTS.items():
        client = httpx.Client(base_url=BASE, timeout=30, follow_redirects=False)
        response = client.post("/api/v1/auth/login",
                               json={"username": username, "password": password})
        if response.status_code != 200:
            print(f"[{role}] LOGIN FAILED {response.status_code} {response.text[:300]}")
            failures += 1
            continue
        print(f"[{role}] login ok")
        if role == "ta":
            token = response.json()["data"]["csrf"]
            response = client.post("/api/v1/auth/switch-role", json={"role": "ta"},
                                   headers={"X-CSRF-Token": token})
            if response.status_code != 200:
                print(f"[{role}] SWITCH FAILED {response.text[:200]}")
                failures += 1
                continue
            print(f"[{role}] switched to ta")
        for path in PATHS[role]:
            try:
                r = client.get(path)
            except Exception as exc:
                print(f"  EXC {path}: {exc}")
                failures += 1
                continue
            mark = "OK " if r.status_code < 400 else "FAIL"
            if r.status_code >= 400:
                failures += 1
                print(f"  {mark} {r.status_code} {path} :: {r.text[:200]}")
            else:
                print(f"  {mark} {r.status_code} {path}")
        client.close()
    print("failures:", failures)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
