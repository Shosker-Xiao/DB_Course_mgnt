from __future__ import annotations

from app.modules.nlq.parser import Vocab, parse


def vocab() -> Vocab:
    return Vocab(
        colleges=[("计算机学院", "C001"), ("数学学院", "C002")],
        courses=[("数据库系统原理", "CS000006", "数据库系统原理"),
                 ("操作系统", "CS000004", "操作系统"),
                 ("机器学习", "CS000011", "机器学习")],
        teachers=["张伟", "王芳"],
        semesters=["2026-2027-1", "2025-2026-2"],
        current_semester="2026-2027-1",
    )


def test_course_search_slots():
    result = parse("计算机学院这学期有哪些3学分的选修课", vocab())
    assert result["intent"] == "course_search"
    plan = result["plan"]
    assert plan["filters"]["college"] == "计算机学院"
    assert plan["filters"]["semester"] == "2026-2027-1"
    assert plan["filters"]["nature"] == "选修"
    assert plan["filters"]["credit_gte"] == 3
    assert plan["filters"]["credit_lte"] == 3


def test_my_grades_intent():
    result = parse("我上学期绩点多少", vocab())
    assert result["intent"] == "my_grades"


def test_schedule_weekday():
    result = parse("我周三有哪些课", vocab())
    assert result["intent"] == "my_schedule"
    assert result["plan"]["filters"]["weekday"] == 3


def test_recommend_intent():
    result = parse("有什么适合我的选修课", vocab())
    assert result["intent"] == "recommend"


def test_stats_college_intent():
    result = parse("各学院平均分排名", vocab())
    assert result["intent"] == "stats_college"


def test_low_confidence_clarify():
    result = parse("你好", vocab())
    assert result["intent"] == "clarify"
    assert result["suggestions"]


def test_compare_extracts_courses():
    result = parse("数据库系统原理和操作系统哪个给分高", vocab())
    assert result["intent"] == "course_compare"
    assert set(result["plan"]["filters"]["course_ids"]) >= {"CS000006", "CS000004"}
