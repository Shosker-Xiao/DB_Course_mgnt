from __future__ import annotations

import time

from app.core.errors import AppError
from app.core.permissions import Actor
from app.db.uow import uow
from app.modules.nlq import repository as repo
from app.modules.nlq.parser import parse

_vocab_cache: tuple[float, object] | None = None
_CACHE_TTL = 60

EXAMPLES = [
    "计算机学院这学期有哪些3学分的选修课",
    "数据库系统原理和操作系统哪个给分高",
    "我上学期绩点多少",
    "我周三有哪些课",
    "数据库系统原理1班有多少人",
    "张老师这学期带了几门课",
    "各学院平均分排名",
    "有什么适合我的选修课",
]


class NLQService:
    def _vocab(self, actor: Actor):
        global _vocab_cache
        now = time.time()
        if _vocab_cache and now - _vocab_cache[0] < _CACHE_TTL:
            return _vocab_cache[1]
        with uow(actor) as conn:
            vocab = repo.load_vocab(conn)
        _vocab_cache = (now, vocab)
        return vocab

    def examples(self) -> list[str]:
        return EXAMPLES

    def ask(self, actor: Actor, text: str) -> dict:
        if not text or not text.strip():
            raise AppError("VALIDATION_ERROR", 422, "问题不能为空")
        vocab = self._vocab(actor)
        parsed = parse(text, vocab)
        if parsed["intent"] == "clarify":
            return {
                "intent": "clarify",
                "interpretation": parsed["explain"],
                "suggestions": parsed["suggestions"],
                "plan": None,
                "columns": [],
                "rows": [],
                "total": 0,
            }
        plan = parsed["plan"]
        columns, rows, total = self._execute(actor, plan)
        return {
            "intent": plan["intent"],
            "interpretation": parsed["explain"],
            "plan": plan,
            "columns": [{"key": k, "title": t} for k, t in columns],
            "rows": rows,
            "total": total,
            "confidence": parsed["confidence"],
        }

    def _execute(self, actor: Actor, plan: dict) -> tuple[list[tuple[str, str]], list[dict], int]:
        intent = plan["intent"]
        f = plan["filters"]
        limit = int(plan.get("limit") or 20)

        if intent == "course_search":
            from app.modules.nlq.repository import load_vocab
            from app.modules.search.service import SearchService
            sort = plan.get("sort") or {}
            sort_key = {"avg_score": "score_desc", "enroll_count": "enroll_desc",
                        "credit": "credit_desc"}.get(sort.get("field", ""), None)
            college_id = None
            if f.get("college"):
                with uow(actor) as conn:
                    vocab = load_vocab(conn)
                college_id = dict(vocab.colleges).get(f["college"])
            rows, total = SearchService().search(
                actor, keyword=f.get("keyword"), college_id=college_id,
                nature=f.get("nature"), semester_id=f.get("semester"), sort=sort_key,
                page=1, page_size=min(limit, 50),
            )
            if f.get("credit_gte") is not None:
                rows = [r for r in rows if float(r.get("学分") or 0) >= float(f["credit_gte"])]
            if f.get("credit_lte") is not None:
                rows = [r for r in rows if float(r.get("学分") or 0) <= float(f["credit_lte"])]
            total = len(rows) if (f.get("credit_gte") is not None or f.get("credit_lte") is not None) else total
            columns = [("课程号", "课程号"), ("课程名", "课程名"), ("学分", "学分"),
                       ("课程性质", "性质"), ("开课学院", "学院"), ("平均分", "平均分"),
                       ("选课人数", "选课人数")]
            return columns, rows, total

        if intent == "course_compare":
            from app.modules.search.service import SearchService
            ids = f.get("course_ids") or []
            rows = SearchService().compare(actor, ids, f.get("semester"))
            columns = [("course_id", "课程号"), ("course_name", "课程名"), ("credit", "学分"),
                       ("college", "学院"), ("avg_score", "平均分"), ("pass_rate", "及格率"),
                       ("enroll_count", "选课人数")]
            return columns, rows, len(rows)

        if intent == "my_grades":
            from app.modules.grade.service import GradeService
            data = GradeService().my_grades(actor, f.get("semester"))
            columns = [("semester_id", "学期"), ("course_name", "课程"), ("credit", "学分"),
                       ("total", "总评"), ("gpa", "绩点")]
            return columns, data["rows"], len(data["rows"])

        if intent == "my_schedule":
            from app.modules.enrollment.service import EnrollmentService
            rows = EnrollmentService().my_schedule(actor, f.get("semester"))
            weekday = f.get("weekday")
            if weekday:
                rows = [r for r in rows if f"{weekday}:" in str(r.get("time", ""))]
            columns = [("course_name", "课程"), ("teacher_name", "教师"),
                       ("time", "上课时间"), ("location", "地点")]
            return columns, rows, len(rows)

        if intent == "section_roster":
            from app.modules.academic import repository as academic_repo
            from app.modules.enrollment.service import EnrollmentService
            vocab = None
            with uow(actor) as conn:
                vocab = repo.load_vocab(conn)
                course_id = (f.get("course_ids") or [None])[0]
                if not course_id and f.get("keyword"):
                    for name, cid, _base in vocab.courses:
                        if f["keyword"] in name:
                            course_id = cid
                            break
                if not course_id:
                    raise AppError("NLQ_UNSUPPORTED", 400, "请指明课程名")
                semester = f.get("semester") or vocab.current_semester
                sections, _ = academic_repo.list_sections(
                    conn, actor_role=actor.current_role, student_id=actor.student_id,
                    teacher_id=actor.teacher_id, semester_id=semester, course_id=course_id,
                    keyword=None, status=None, page=1, size=1,
                )
            if not sections:
                raise AppError("NOT_FOUND", 404, "没有找到对应教学班")
            rows = EnrollmentService().roster(actor, sections[0]["教学班号"])
            columns = [("student_id", "学号"), ("name", "姓名"), ("class_no", "班级")]
            return columns, rows, len(rows)

        if intent == "teacher_workload":
            from app.modules.statistics.service import StatisticsService
            rows = StatisticsService().teacher_workload(actor, f.get("semester"))
            teacher = f.get("teacher")
            if teacher:
                rows = [r for r in rows if teacher in str(r.get("teacher_name", ""))]
            columns = [("teacher_name", "教师"), ("college", "学院"),
                       ("section_count", "教学班数"), ("student_count", "学生数")]
            return columns, rows, len(rows)

        if intent == "stats_college":
            from app.modules.nlq.repository import load_vocab
            from app.modules.statistics.service import StatisticsService
            with uow(actor) as conn:
                vocab = repo.load_vocab(conn)
                semester = f.get("semester") or vocab.current_semester
                college_id = dict(vocab.colleges).get(f.get("college")) if f.get("college") else None
                if college_id:
                    rows = repo.college_ranking(conn, semester)
                    rows = [r for r in rows if r["名称"] == f["college"]]
                else:
                    rows = repo.college_ranking(conn, semester)
            columns = [("名称", "学院"), ("选课人数", "选课人数"),
                       ("平均分", "平均分"), ("及格率", "及格率")]
            return columns, rows, len(rows)

        if intent == "recommend":
            from app.modules.recommend.service import RecommendService
            rows = RecommendService().for_student(actor, limit=min(limit, 12))
            columns = [("课程名", "课程"), ("学分", "学分"), ("教师", "教师"),
                       ("推荐分", "推荐分"), ("推荐理由", "理由")]
            return columns, rows, len(rows)

        raise AppError("NLQ_UNSUPPORTED", 400, "暂不支持这类问法")
