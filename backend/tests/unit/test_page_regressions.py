from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from app import pages
from app.modules.academic import repository as repo
from app.modules.academic import service
from app.modules.grade import repository as grades
from app.web import templates
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient


@pytest.fixture
def web(monkeypatch):
    app = FastAPI()
    app.include_router(pages.router)
    actor = SimpleNamespace(
        current_role="teacher", name="测试", username="demo", student_id=None, teacher_id="T1"
    )

    def current(request: Request):
        request.state.actor = actor
        return actor

    app.dependency_overrides[pages.get_actor] = current
    app.dependency_overrides[pages.require_csrf] = lambda: None
    with TestClient(app, follow_redirects=False) as client:
        yield client, actor


@pytest.mark.parametrize(
    "action,method", [("submit", "submit"), ("review", "review"), ("publish-request", "request_publish")]
)
def test_grade_action(web, monkeypatch, action, method):
    fn = Mock(return_value=1)
    monkeypatch.setattr(pages.grade, method, fn)
    result = web[0].post("/teacher/sections/9/scores/" + action)
    assert result.status_code == 303
    fn.assert_called_once()


def test_large_class(web, monkeypatch):
    monkeypatch.setattr(
        pages.academic, "get_section", lambda *_: {"课程名": "测试", "容量": 300, "教学班号": 9}
    )
    rows = [dict(enrollment_id=i, name=f"Student{i}", status="未录入") for i in range(1, 301)]
    monkeypatch.setattr(pages.grade, "list_scores", lambda a, s, p, size: (rows[:size], 300, {"total": 300}))
    save = Mock()
    monkeypatch.setattr(pages.grade, "save", save)
    url = "/teacher/sections/9/scores"
    assert "Student300" in web[0].get(url).text
    assert "0 到 100" in web[0].post(url + "/300", data={"usual": 101}).text
    save.assert_not_called()
    html = web[0].post(url + "/300", data={"usual": 0, "final": 100}).text
    assert "Student300" in html and "hx-swap-oob" in html
    save.assert_called_once()


@pytest.mark.parametrize("nature", ["必修", "选修", "通识", ""])
def test_section_filter(web, monkeypatch, nature):
    client, actor = web
    actor.current_role = "student"
    actor.student_id = "S1"
    monkeypatch.setattr(pages.academic, "list_semesters", lambda a: [{"学期号": "A", "是否当前": 1}])
    monkeypatch.setattr(pages.enrollment, "select", lambda *_: None)
    monkeypatch.setattr(service, "uow", lambda a: nullcontext(None))
    monkeypatch.setattr(pages.enrollment, "my_schedule", lambda *_: [])
    queries = []

    def capture(c, sql, params):
        queries.append((sql, params))
        return {"n": 0} if "COUNT(" in sql else []

    monkeypatch.setattr(repo, "query_one", capture)
    monkeypatch.setattr(repo, "query_all", capture)
    data = dict(nature=nature, semester="A", keyword="数据库", page=2)
    assert client.get("/student/courses", params=data).status_code == 200
    assert (
        client.post(
            "/student/courses/select", data=dict(data, section_id=1), follow_redirects=True
        ).status_code
        == 200
    )
    assert len(queries) == 4
    for sql, params in queries:
        assert ("c.课程性质 = :nature" in sql) == bool(nature)
        assert params.get("nature") == (nature or None)
        assert params["kw"] == "%数据库%" and params["sem"] == "A"


def test_publish_key(monkeypatch):
    query = Mock(side_effect=[None, {"n": 1}, {"审批号": 12}])
    monkeypatch.setattr(grades, "query_one", query)
    assert grades.request_publish(None, 9, 1) == 12
    assert "NEWID()" in query.call_args.args[1]


def test_templates():
    for name in templates.env.list_templates():
        templates.env.get_template(name)


@pytest.mark.parametrize(
    "role,url,data",
    [
        ("teacher", "/teacher/sections/9/tas", {"student_id": "123"}),
        ("affairs", "/affairs/approvals/9/action", {"action": "approve", "comment": "长" * 201}),
        (
            "affairs",
            "/affairs/courses",
            dict(course_id="C", name="测试", hours=32, credit=3, college_id="0001", nature="必修"),
        ),
    ],
)
def test_invalid_form(web, role, url, data):
    web[1].current_role = role
    response = web[0].post(url, data=data)
    assert response.status_code == 303 and "?err=" in response.headers["location"]


@pytest.mark.parametrize("path,role", [("/teacher/approvals", "teacher"), ("/affairs/approvals", "affairs")])
def test_pending_page(web, monkeypatch, path, role):
    web[1].current_role = role
    pending = Mock(return_value=([], 121))
    monkeypatch.setattr(pages.approval, "pending", pending)
    html = web[0].get(path + "?page=6").text
    assert path + "?page=7" in html and path + "?page=5" in html
    pending.assert_called_once_with(web[1], 6, 20)
    assert web[0].get(path + "?page=20").headers["location"] == path + "?page=7"


def test_ta_switch(web):
    from app.core.errors import AppError

    client, actor = web
    actor.current_role = "ta"
    assert client.get("/student/courses").headers["location"].startswith("/profile?")
    for action in [pages.enrollment.select, pages.enrollment.drop]:
        with pytest.raises(AppError) as error:
            action(actor, 9)
        assert error.value.status == 403


@pytest.mark.parametrize("data", [{"usual": 90}, {"final": 70}, {}, {"usual": -1, "final": 50}])
def test_incomplete_score(data):
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        pages.ScoreSaveIn(**data)


def test_grade_states():
    template = templates.env.get_template("partials/score_row.html")
    for status in ("未录入", "待提交", "待教师审核", "待教务审核", "已退回", "已发布"):
        html = template.render(
            actor={"current_role": "teacher"},
            section={"教学班号": 1},
            row={"enrollment_id": 1, "status": status},
        )
        assert ("hx-post" in html) == (status in ("未录入", "待提交", "已退回"))
