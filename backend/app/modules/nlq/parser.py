from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Vocab:
    colleges: list[tuple[str, str]] = field(default_factory=list)   # (名称, 编号)
    courses: list[tuple[str, str, str]] = field(default_factory=list)  # (名称, 编号, 基础名)
    teachers: list[str] = field(default_factory=list)
    semesters: list[str] = field(default_factory=list)
    current_semester: str | None = None


INTENT_KEYWORDS: dict[str, dict[str, int]] = {
    "course_search": {"课程": 2, "有哪些": 2, "选修": 2, "学分": 1, "学院": 1,
                       "开设": 2, "查询": 2},
    "course_compare": {"比较": 3, "对比": 3, "哪个": 2, "哪门": 2, "给分": 2, "更高": 2},
    "my_grades": {"我": 2, "绩点": 3, "成绩": 2, "上学期": 2, "成绩单": 3},
    "my_schedule": {"我": 2, "课表": 3, "周": 2, "几点": 1, "有课": 2, "星期": 3},
    "section_roster": {"名单": 3, "多少人": 3, "教学班": 2, "班": 1, "人数": 2},
    "teacher_workload": {"老师": 3, "带": 2, "几门": 2, "工作量": 3, "教师": 2},
    "stats_college": {"学院": 2, "排名": 3, "平均": 2, "统计": 2, "及格率": 2},
    "recommend": {"推荐": 3, "适合": 2, "选什么": 2, "建议": 2},
}

ALLOWED_FILTERS = {
    "college", "semester", "nature", "credit_gte", "credit_lte", "keyword",
    "teacher", "course_ids", "weekday", "metric",
}


def normalize(text: str) -> str:
    out = []
    for ch in text.strip():
        code = ord(ch)
        if 0xFF01 <= code <= 0xFF5E:
            out.append(chr(code - 0xFEE0))
        else:
            out.append(ch)
    s = "".join(out)
    for junk in ("《", "》", "“", "”", "\"", "'", "请问", "一下", "帮我", "我想"):
        s = s.replace(junk, " ")
    return re.sub(r"\s+", " ", s).strip()


def _score(norm: str, intent: str) -> int:
    return sum(weight for kw, weight in INTENT_KEYWORDS[intent].items() if kw in norm)


def parse(text: str, vocab: Vocab) -> dict:
    norm = normalize(text)
    scores = {intent: _score(norm, intent) for intent in INTENT_KEYWORDS}
    # 规则加权
    if re.search(r"周[一二三四五六日天]", norm):
        scores["my_schedule"] += 3
    if "适合" in norm or "选什么" in norm:
        scores["recommend"] += 4
    if "推荐" in norm:
        scores["recommend"] += 3
    if "各学院" in norm or "学院排名" in norm:
        scores["stats_college"] += 3
    if "和" in norm and "哪个" in norm:
        scores["course_compare"] += 3
    if re.search(r"\d+(\.\d+)?\s*学分", norm) and "课" in norm:
        scores["course_search"] += 2

    intent = max(scores, key=lambda k: scores[k])
    confidence = min(1.0, scores[intent] / 6.0)
    suggestions = [i for i, s in scores.items() if s > 0][:3]
    if confidence < 0.35:
        return {
            "intent": "clarify",
            "filters": {},
            "confidence": confidence,
            "suggestions": suggestions or ["course_search", "my_grades", "recommend"],
            "plan": None,
            "explain": "没有完全理解问题，请换个说法或点击候选意图。",
        }

    filters: dict = {}
    # 学院
    for name, cid in sorted(vocab.colleges, key=lambda x: -len(x[0])):
        if name in norm:
            filters["college"] = name
            filters["college_id"] = cid
            break
    # 课程（最长匹配）
    matched: list[tuple[str, str, str]] = []
    for name, cid, base in sorted(vocab.courses, key=lambda x: -len(x[0])):
        if name in norm or (len(base) >= 2 and base in norm):
            if any(name in m[0] for m in matched):
                continue
            matched.append((name, cid, base))
    if matched:
        filters["keyword"] = matched[0][2]
        filters["course_ids"] = [m[1] for m in matched[:5]]
        filters["course_names"] = [m[2] for m in matched[:5]]
    # 学期
    m = re.search(r"(\d{4}-\d{4}-[1-3])", norm)
    if m:
        filters["semester"] = m.group(1)
    elif "这学期" in norm or "本学期" in norm or "当前学期" in norm:
        filters["semester"] = vocab.current_semester
    # 性质
    for nature in ("必修", "选修", "通识"):
        if nature in norm:
            filters["nature"] = nature
            break
    # 学分
    credit = re.search(r"(\d+(?:\.\d+)?)\s*学分", norm)
    if credit:
        value = float(credit.group(1))
        if any(k in norm for k in ("以上", "至少", "不低于", ">=")):
            filters["credit_gte"] = value
        elif any(k in norm for k in ("以下", "以内", "不超过")):
            filters["credit_lte"] = value
        else:
            filters["credit_gte"] = value
            filters["credit_lte"] = value
    # 教师
    for name in sorted(vocab.teachers, key=len, reverse=True):
        if name in norm:
            filters["teacher"] = name
            break
    # 星期
    wd = re.search(r"周([一二三四五六日天])", norm)
    if wd:
        filters["weekday"] = "一二三四五六日天".index(wd.group(1)) + 1
    # 数量
    lim = re.search(r"(?:前|top)?\s*(\d{1,2})\s*(?:门|条|个|名)", norm)
    limit = int(lim.group(1)) if lim else 20
    limit = max(1, min(limit, 50))
    # 排序
    sort = None
    if any(k in norm for k in ("给分高", "平均分", "分数高")):
        sort = {"field": "avg_score", "order": "desc"}
    elif any(k in norm for k in ("选课人数", "热门", "人多")):
        sort = {"field": "enroll_count", "order": "desc"}
    elif "学分" in norm and "高" in norm:
        sort = {"field": "credit", "order": "desc"}

    allowed = {"course_search": {"college", "semester", "nature", "credit_gte",
                                 "credit_lte", "keyword", "sort", "limit"},
               "course_compare": {"course_ids", "course_names"},
               "my_grades": {"semester"},
               "my_schedule": {"weekday", "semester"},
               "section_roster": {"course_ids", "keyword", "semester"},
               "teacher_workload": {"teacher", "semester"},
               "stats_college": {"college", "semester", "metric"},
               "recommend": {"limit"}}[intent]
    clean = {k: v for k, v in filters.items() if k in allowed and v not in (None, "", [])}
    plan = {"intent": intent, "filters": clean, "sort": sort, "limit": limit}
    return {
        "intent": intent,
        "filters": clean,
        "confidence": confidence,
        "suggestions": suggestions,
        "plan": plan,
        "explain": explain(plan, filters.get("college")),
    }


def explain(plan: dict, college_name: str | None = None) -> str:
    intent = plan["intent"]
    f = plan["filters"]
    labels = {
        "course_search": "课程查询", "course_compare": "课程对比", "my_grades": "我的成绩",
        "my_schedule": "我的课表", "section_roster": "教学班名单", "teacher_workload": "教师工作量",
        "stats_college": "学院统计", "recommend": "课程推荐",
    }
    parts = [labels.get(intent, intent)]
    if college_name:
        parts.append(college_name)
    if f.get("semester"):
        parts.append(str(f["semester"]))
    if f.get("nature"):
        parts.append(str(f["nature"]))
    if "credit_gte" in f:
        parts.append(f"学分≥{f['credit_gte']}")
    if "credit_lte" in f and f.get("credit_lte") != f.get("credit_gte"):
        parts.append(f"学分≤{f['credit_lte']}")
    if f.get("keyword"):
        parts.append(f"关键词：{f['keyword']}")
    if f.get("teacher"):
        parts.append(f"教师：{f['teacher']}")
    if f.get("weekday"):
        parts.append(f"周{'一二三四五六日'[int(f['weekday']) - 1]}")
    return " · ".join(parts)
