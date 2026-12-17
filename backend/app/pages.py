from __future__ import annotations

import re
from datetime import datetime
from urllib.parse import quote, urlencode

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, ValidationError

from app.core.deps import client_ip, get_actor, optional_actor, require_csrf, user_agent
from app.core.errors import AppError
from app.core.permissions import Actor
from app.modules.academic.schemas import CourseIn, OpenSectionIn, SemesterIn
from app.modules.academic.service import AcademicService
from app.modules.approval.schemas import ApprovalActionIn
from app.modules.approval.service import ApprovalService
from app.modules.audit.service import AuditService
from app.modules.auth.router import clear_auth_cookies, set_auth_cookies
from app.modules.auth.service import AuthService
from app.modules.enrollment.service import EnrollmentService
from app.modules.grade.schemas import ReviewIn, ScoreSaveIn
from app.modules.grade.service import GradeService
from app.modules.nlq.service import NLQService
from app.modules.plan.schemas import PlanCourseIn, PlanIn
from app.modules.plan.service import PlanService
from app.modules.recommend.service import RecommendService
from app.modules.search.service import SearchService
from app.modules.statistics.service import StatisticsService
from app.modules.ta.schemas import TAIn
from app.modules.ta.service import TAService
from app.modules.transfer.service import TransferService
from app.web import render

router = APIRouter(include_in_schema=False, dependencies=[Depends(require_csrf)])
public_router = APIRouter(include_in_schema=False)

auth = AuthService()
academic = AcademicService()
enrollment = EnrollmentService()
grade = GradeService()
approval = ApprovalService()
ta_service = TAService()
plan_service = PlanService()
stats_service = StatisticsService()
recommend = RecommendService()
search_service = SearchService()
nlq = NLQService()
transfer = TransferService()
audit = AuditService()


def _form_model[T: BaseModel](model: type[T], **fields) -> T:
    try:
        return model(**fields)
    except ValidationError as exc:
        labels = {
            "student_id": "学生学号", "duty": "助教职责", "comment": "审核意见",
            "semester_id": "学期号", "year": "学年", "term": "学期序号", "name": "课程名",
            "course_id": "课程号", "credit": "学分", "hours": "学时", "nature": "课程性质",
            "college_id": "学院号", "capacity": "容量", "time": "上课时间", "location": "地点",
            "major_id": "专业号", "grade": "入学年级", "version": "版本", "total_credits": "总学分",
            "attribute": "属性", "action": "审批动作",
        }
        invalid = "、".join(labels.get(str(e["loc"][0]), "输入项") for e in exc.errors())
        raise AppError("VALIDATION_ERROR", 422, f"请检查{invalid}的格式、长度或取值范围") from exc


def require_role(actor: Actor, *roles: str) -> None:
    if actor.current_role == "sysadmin":
        return
    if actor.current_role not in roles:
        raise AppError("AUTH_FORBIDDEN", 403, "当前角色不能访问该页面")


def _current_semester(actor: Actor) -> str | None:
    semesters = academic.list_semesters(actor)
    for s in semesters:
        if s["是否当前"]:
            return s["学期号"]
    return semesters[0]["学期号"] if semesters else None


def _page_no(request: Request) -> int:
    try:
        return max(1, int(request.query_params.get("page", "1")))
    except (TypeError, ValueError):
        return 1


def _page_count(total: int, size: int) -> int:
    return max(1, (total + size - 1) // size) if total else 1


DAY_NAMES = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def _parse_time_slots(value: str) -> list[tuple[int, int, int]]:
    slots: list[tuple[int, int, int]] = []
    for part in (value or "").split(";"):
        match = re.fullmatch(r"\s*([1-7])\s*:\s*(\d{1,2})\s*-\s*(\d{1,2})\s*", part)
        if not match:
            continue
        day, start, end = (int(item) for item in match.groups())
        if 1 <= start <= end <= 14:
            slots.append((day, start, end))
    return slots


def _schedule_view(rows: list[dict]) -> tuple[list[dict], list[dict]]:
    courses: list[dict] = []
    timetable: list[dict] = []
    for index, row in enumerate(rows):
        item = dict(row)
        slots = _parse_time_slots(item.get("time"))
        item["slots"] = slots
        item["color"] = index % 8 + 1
        item["time_text"] = "、".join(
            f"{DAY_NAMES[day - 1]} {start}-{end} 节" for day, start, end in slots
        ) or (item.get("time") or "-")
        courses.append(item)
        for day, start, end in slots:
            timetable.append({"row": item, "day": day, "start": start, "span": end - start + 1})
    return courses, timetable


# ---------------- 登录 / 首页 ----------------
@public_router.get("/login")
def login_page(request: Request):
    try:
        actor = optional_actor(request)
    except AppError:
        actor = None
    if actor:
        return RedirectResponse("/", status_code=303)
    return render(request, "auth/login.html", {"next": request.query_params.get("next", "/")})


@public_router.post("/login")
def login_submit(request: Request,
                 username: str = Form(...), password: str = Form(...),
                 next: str = Form("/")):
    try:
        result = auth.login(username, password, client_ip(request), user_agent(request))
    except AppError as exc:
        return render(request, "auth/login.html",
                      {"error": exc.message, "username": username, "next": next},
                      status_code=exc.status)
    target = next if next.startswith("/") and not next.startswith("//") else "/"
    redirect = RedirectResponse(target, status_code=303)
    set_auth_cookies(redirect, result.token, result.csrf)
    return redirect


@public_router.get("/register")
def register_page(request: Request):
    return render(request, "auth/register.html", {"title": "学生注册"})


@public_router.post("/register")
def register_submit(request: Request, student_id: str = Form(...), name: str = Form(...),
                    username: str = Form(...), password: str = Form(...),
                    confirm: str = Form(...)):
    if password != confirm:
        return render(request, "auth/register.html",
                      {"title": "学生注册", "error": "两次输入的密码不一致",
                       "student_id": student_id, "name": name, "username": username},
                      status_code=422)
    try:
        auth.register_student(student_id, name, username, password)
    except AppError as exc:
        return render(request, "auth/register.html",
                      {"title": "学生注册", "error": exc.message,
                       "student_id": student_id, "name": name, "username": username},
                      status_code=exc.status)
    return render(request, "auth/register.html",
                  {"title": "学生注册", "success": "注册已提交，等待教务审核后即可登录"})


@router.post("/logout")
def logout(request: Request, actor: Actor = Depends(get_actor)):
    auth.logout(actor, client_ip(request), user_agent(request))
    response = RedirectResponse("/login", status_code=303)
    clear_auth_cookies(response)
    return response


@router.get("/")
def home(request: Request, actor: Actor = Depends(get_actor)):
    ctx: dict = {"title": "首页"}
    try:
        if actor.current_role in ("student", "ta"):
            schedule = enrollment.my_schedule(actor, _current_semester(actor))
            schedule, home_timetable = _schedule_view(schedule)
            grades = grade.my_grades(actor, None)
            plan = plan_service.my_plan(actor)
            recs = recommend.for_student(actor, 3)
            ctx.update({"schedule": schedule, "home_timetable": home_timetable,
                        "grades": grades, "plan": plan, "recs": recs})
            if actor.current_role == "ta":
                ctx["ta_sections"] = ta_service.my_sections(actor)
        elif actor.current_role == "teacher":
            sections, _ = academic.list_sections(
                actor, semester_id=_current_semester(actor), course_id=None, keyword=None,
                status=None, page=1, page_size=50)
            ctx.update({"sections": sections})
        elif actor.current_role in ("affairs", "sysadmin"):
            sem = _current_semester(actor)
            ctx["overview"] = stats_service.overview(actor, sem)
            rows, total = approval.pending(actor, 1, 5)
            ctx.update({"pending": rows, "pending_total": total, "semester": sem})
        elif actor.current_role == "auditor":
            ctx["audit_stats"] = audit.stats(actor, 7)
    except AppError as exc:
        ctx["err"] = exc.message
    return render(request, "home/index.html", ctx)


# ---------------- 学生 ----------------
@router.get("/student/courses")
def student_courses(request: Request, actor: Actor = Depends(get_actor)):
    if actor.current_role == "ta":
        return RedirectResponse("/profile?msg=" + quote("请先切换为学生身份，再选课或退课"), status_code=303)
    require_role(actor, "student")
    semesters = academic.list_semesters(actor)
    current = _current_semester(actor)
    semester = request.query_params.get("semester") or current
    keyword = request.query_params.get("keyword") or None
    nature = request.query_params.get("nature") or None
    try:
        page_no = max(1, int(request.query_params.get("page", "1")))
    except ValueError:
        page_no = 1
    sections, total = academic.list_sections(
        actor, semester_id=semester, course_id=None, keyword=keyword, nature=nature,
        status="可选", page=page_no, page_size=20)
    pages = (total + 19) // 20
    my_rows = enrollment.my_schedule(actor, semester)
    return render(request, "student/courses.html", {
        "title": "选课与退课", "sections": sections, "total": total,
        "semesters": semesters, "semester": semester, "keyword": keyword or "",
        "nature": nature or "", "current": current, "page": page_no, "pages": pages,
        "my_rows": my_rows,
        "message": request.query_params.get("msg") or None,
        "error": request.query_params.get("err") or None,
    })


@router.post("/student/courses/select")
def student_select(request: Request, actor: Actor = Depends(get_actor),
                   section_id: int = Form(...), semester: str = Form(""),
                   keyword: str = Form(""), nature: str = Form(""), page_no: int = Form(1, alias="page")):
    require_role(actor, "student", "ta")
    message = error = None
    try:
        enrollment.select(actor, section_id)
        message = "选课成功"
    except AppError as exc:
        error = exc.message
    params = {"semester": semester or _current_semester(actor)}
    if keyword:
        params["keyword"] = keyword
    if nature:
        params["nature"] = nature
    if page_no > 1:
        params["page"] = str(page_no)
    params["msg" if message else "err"] = message or error or "操作失败"
    return RedirectResponse("/student/courses?" + urlencode(params), status_code=303)


@router.post("/student/courses/drop")
def student_courses_drop(request: Request, actor: Actor = Depends(get_actor),
                         enrollment_id: int = Form(...), semester: str = Form("")):
    require_role(actor, "student", "ta")
    message = error = None
    try:
        enrollment.drop(actor, enrollment_id)
        message = "退课成功"
    except AppError as exc:
        error = exc.message
    params = {"semester": semester or _current_semester(actor)}
    params["msg" if message else "err"] = message or error or "操作失败"
    return RedirectResponse("/student/courses?" + urlencode(params), status_code=303)


@router.get("/student/schedule")
def student_schedule(request: Request, actor: Actor = Depends(get_actor)):
    require_role(actor, "student", "ta")
    semesters = academic.list_semesters(actor)
    current = _current_semester(actor)
    semester = request.query_params.get("semester") or current
    rows = enrollment.my_schedule(actor, semester)
    courses, timetable = _schedule_view(rows)
    return render(request, "student/schedule.html", {
        "title": "我的课表", "rows": courses, "timetable": timetable,
        "semesters": semesters, "semester": semester, "current": current,
    })


@router.post("/student/schedule/drop")
def student_drop(request: Request, actor: Actor = Depends(get_actor),
                 enrollment_id: int = Form(...), semester: str = Form("")):
    require_role(actor, "student", "ta")
    message = error = None
    try:
        enrollment.drop(actor, enrollment_id)
        message = "退课成功"
    except AppError as exc:
        error = exc.message
    semester = semester or _current_semester(actor)
    rows = enrollment.my_schedule(actor, semester)
    courses, timetable = _schedule_view(rows)
    return render(request, "partials/schedule_table.html",
                  {"rows": courses, "timetable": timetable, "semester": semester,
                   "message": message, "error": error})


@router.get("/student/grades")
def student_grades(request: Request, actor: Actor = Depends(get_actor)):
    require_role(actor, "student", "ta")
    semester = request.query_params.get("semester") or None
    data = grade.my_grades(actor, semester)
    semesters = academic.list_semesters(actor)
    return render(request, "student/grades.html", {
        "title": "我的成绩", "data": data, "semesters": semesters,
        "semester": semester or "",
    })


@router.get("/student/plan")
def student_plan(request: Request, actor: Actor = Depends(get_actor)):
    require_role(actor, "student", "ta")
    return render(request, "student/plan.html",
                  {"title": "培养方案", "data": plan_service.my_plan(actor)})


@router.get("/student/recommend")
def student_recommend(request: Request, actor: Actor = Depends(get_actor)):
    require_role(actor, "student", "ta")
    return render(request, "student/recommend.html",
                  {"title": "课程推荐", "rows": recommend.for_student(actor, 6)})


@router.post("/student/recommend/select")
def student_recommend_select(request: Request, actor: Actor = Depends(get_actor),
                             section_id: int = Form(...)):
    require_role(actor, "student", "ta")
    try:
        enrollment.select(actor, section_id)
        return RedirectResponse("/student/schedule?msg=" + quote("选课成功"), status_code=303)
    except AppError as exc:
        return RedirectResponse("/student/recommend?err=" + quote(exc.message), status_code=303)


# ---------------- 教师 / 助教 ----------------
@router.get("/teacher/sections")
def teacher_sections(request: Request, actor: Actor = Depends(get_actor)):
    require_role(actor, "teacher", "ta")
    sections, total = academic.list_sections(
        actor, semester_id=None, course_id=None, keyword=None, status=None,
        page=1, page_size=100)
    semesters = academic.list_semesters(actor)
    courses = academic.all_courses(actor)
    return render(request, "teacher/sections.html", {
        "title": "我的教学班", "sections": sections, "total": total,
        "semesters": semesters, "courses": courses,
        "current": _current_semester(actor),
    })


@router.post("/teacher/sections")
def teacher_open_section(request: Request, actor: Actor = Depends(get_actor),
                         course_id: str = Form(...), semester_id: str = Form(...),
                         time: str = Form(...), location: str = Form(...),
                         capacity: int = Form(...)):
    require_role(actor, "teacher")
    try:
        academic.open_section(actor, _form_model(OpenSectionIn,
            course_id=course_id, semester_id=semester_id, time=time,
            location=location, capacity=capacity))
        return RedirectResponse("/teacher/sections?msg=" + quote("开课申请已提交"), status_code=303)
    except AppError as exc:
        return RedirectResponse("/teacher/sections?err=" + quote(exc.message), status_code=303)


@router.get("/teacher/sections/{section_id}")
def teacher_section_detail(section_id: int, request: Request,
                           actor: Actor = Depends(get_actor)):
    require_role(actor, "teacher", "ta")
    section = academic.get_section(actor, section_id)
    roster = enrollment.roster(actor, section_id)
    tas = ta_service.list_tas(actor, section_id)
    return render(request, "teacher/section_detail.html", {
        "title": f"教学班 {section['课程名']}", "section": section,
        "roster": roster, "tas": tas,
    })


@router.get("/teacher/sections/{section_id}/scores")
def teacher_scores(section_id: int, request: Request, actor: Actor = Depends(get_actor)):
    require_role(actor, "teacher", "ta", "affairs")
    section = academic.get_section(actor, section_id)
    rows, total, summary = grade.list_scores(actor, section_id, 1, section["容量"])
    return render(request, "teacher/scores.html", {
        "title": f"成绩录入 · {section['课程名']}", "section": section,
        "rows": rows, "summary": summary, "total": total,
    })


@router.post("/teacher/sections/{section_id}/scores/submit")
def teacher_submit_scores(section_id: int, actor: Actor = Depends(get_actor)):
    require_role(actor, "teacher")
    try:
        n = grade.submit(actor, section_id)
        return RedirectResponse(f"/teacher/sections/{section_id}/scores?msg=" + quote(f"已提交 {n} 条"),
                                status_code=303)
    except AppError as exc:
        return RedirectResponse(f"/teacher/sections/{section_id}/scores?err=" + quote(exc.message),
                                status_code=303)


@router.post("/teacher/sections/{section_id}/scores/review")
def teacher_review_scores(section_id: int, actor: Actor = Depends(get_actor),
                          approve: str = Form("1")):
    require_role(actor, "teacher")
    try:
        n = grade.review(actor, section_id, _form_model(ReviewIn, approve=approve == "1"))
        return RedirectResponse(f"/teacher/sections/{section_id}/scores?msg=" + quote(f"已处理 {n} 条"),
                                status_code=303)
    except AppError as exc:
        return RedirectResponse(f"/teacher/sections/{section_id}/scores?err=" + quote(exc.message),
                                status_code=303)


@router.post("/teacher/sections/{section_id}/scores/publish-request")
def teacher_publish_request(section_id: int, actor: Actor = Depends(get_actor)):
    require_role(actor, "teacher")
    try:
        approval_id = grade.request_publish(actor, section_id)
        return RedirectResponse(f"/teacher/sections/{section_id}/scores?msg="
                                + quote(f"已提交教务审批（#{approval_id}）"), status_code=303)
    except AppError as exc:
        return RedirectResponse(f"/teacher/sections/{section_id}/scores?err="
                                + quote(exc.message), status_code=303)


# 注意：动态 enrollment_id 路由必须放在 submit/review/publish-request 静态路径之后，
# 否则 POST /scores/submit 会被当成 enrollment_id 解析，返回“字段校验失败”。
@router.post("/teacher/sections/{section_id}/scores/{enrollment_id}")
def teacher_save_score(section_id: int, enrollment_id: int, request: Request,
                       actor: Actor = Depends(get_actor),
                       usual: str = Form(""), final: str = Form("")):
    require_role(actor, "teacher", "ta")
    error = None
    try:
        grade.save(actor, section_id, enrollment_id, ScoreSaveIn(
            usual=float(usual), final=float(final)))
    except (AppError, ValueError) as exc:
        error = exc.message if isinstance(exc, AppError) else "请填写平时和期末成绩，两项均须为 0 到 100 之间的数字"
    section = academic.get_section(actor, section_id)
    rows, _, summary = grade.list_scores(actor, section_id, 1, section["容量"])
    row = next((r for r in rows if r["enrollment_id"] == enrollment_id), None)
    if row is None:
        raise AppError("NOT_FOUND", 404, "选课记录已变更，请刷新名单")
    if error and row["status"] in ("未录入", "待提交", "已退回"):
        row = {**row, "usual": usual, "final": final}
    return render(request, "partials/score_row.html", {
        "row": row, "section": section, "error": error, "summary": summary, "refresh_summary": True,
    })


@router.post("/teacher/sections/{section_id}/tas")
def teacher_assign_ta(section_id: int, actor: Actor = Depends(get_actor),
                      student_id: str = Form(...), duty: str = Form("")):
    require_role(actor, "teacher")
    try:
        ta_service.assign(actor, section_id, _form_model(TAIn, student_id=student_id, duty=duty or None))
        return RedirectResponse(f"/teacher/sections/{section_id}?msg=" + quote("助教已任命"),
                                status_code=303)
    except AppError as exc:
        return RedirectResponse(f"/teacher/sections/{section_id}?err=" + quote(exc.message),
                                status_code=303)


@router.post("/teacher/sections/{section_id}/tas/{student_id}/revoke")
def teacher_revoke_ta(section_id: int, student_id: str, actor: Actor = Depends(get_actor)):
    require_role(actor, "teacher")
    try:
        ta_service.revoke(actor, section_id, student_id)
        return RedirectResponse(f"/teacher/sections/{section_id}?msg=" + quote("助教已解除"),
                                status_code=303)
    except AppError as exc:
        return RedirectResponse(f"/teacher/sections/{section_id}?err=" + quote(exc.message),
                                status_code=303)


# ---------------- 审批 ----------------
def _pending_page(request: Request, actor: Actor):
    page, size = _page_no(request), 20
    rows, total = approval.pending(actor, page, size)
    pages = _page_count(total, size)
    if page > pages:
        return RedirectResponse(f"{request.url.path}?page={pages}", status_code=303)
    return render(request, "affairs/approvals.html", {
        "title": "审批中心", "rows": rows, "total": total, "page": page, "pages": pages,
    })


@router.get("/teacher/approvals")
def teacher_approvals(request: Request, actor: Actor = Depends(get_actor)):
    require_role(actor, "teacher", "ta")
    return _pending_page(request, actor)


@router.get("/affairs/approvals")
def approvals_page(request: Request, actor: Actor = Depends(get_actor)):
    require_role(actor, "affairs", "teacher", "auditor")
    return _pending_page(request, actor)


@router.get("/affairs/approvals/{approval_id}")
def approval_detail(approval_id: int, request: Request,
                    actor: Actor = Depends(get_actor)):
    require_role(actor, "affairs", "teacher", "auditor")
    return render(request, "affairs/approval_detail.html",
                  {"title": "审批详情", "data": approval.detail(actor, approval_id)})


@router.post("/affairs/approvals/{approval_id}/action")
def approval_action(approval_id: int, actor: Actor = Depends(get_actor),
                    action: str = Form(...), comment: str = Form("")):
    require_role(actor, "affairs")
    try:
        approval.act(actor, approval_id, _form_model(ApprovalActionIn, action=action, comment=comment))
        return RedirectResponse(f"/affairs/approvals/{approval_id}?msg=" + quote("审批完成"),
                                status_code=303)
    except AppError as exc:
        return RedirectResponse(f"/affairs/approvals/{approval_id}?err=" + quote(exc.message),
                                status_code=303)


# ---------------- 教务基础数据 ----------------
@router.get("/affairs/courses")
def affairs_courses(request: Request, actor: Actor = Depends(get_actor)):
    require_role(actor, "affairs")
    keyword = request.query_params.get("keyword") or None
    page = _page_no(request)
    page_size = 20
    rows, total = academic.list_courses(actor, keyword=keyword, college_id=None,
                                        nature=None, page=page, page_size=page_size)
    colleges, _ = academic.list_colleges(actor, 1, 20)
    return render(request, "affairs/courses.html", {
        "title": "课程库", "rows": rows, "total": total, "colleges": colleges,
        "keyword": keyword or "", "page": page, "pages": _page_count(total, page_size),
    })


@router.post("/affairs/courses")
def affairs_create_course(actor: Actor = Depends(get_actor),
                          course_id: str = Form(...), name: str = Form(...),
                          credit: float = Form(...), hours: int = Form(...),
                          nature: str = Form(...), college_id: str = Form(...)):
    require_role(actor, "affairs")
    try:
        academic.save_course(actor, _form_model(CourseIn, course_id=course_id, name=name, credit=credit,
                                             hours=hours, nature=nature, college_id=college_id))
        return RedirectResponse("/affairs/courses?msg=" + quote("课程已创建"), status_code=303)
    except AppError as exc:
        return RedirectResponse("/affairs/courses?err=" + quote(exc.message), status_code=303)


@router.post("/affairs/courses/import")
async def affairs_import_courses(request: Request, actor: Actor = Depends(get_actor),
                                 file: UploadFile = File(...)):
    require_role(actor, "affairs")
    data = await file.read()
    report = None
    error = None
    try:
        report = transfer.import_courses(actor, file.filename, data)
    except AppError as exc:
        error = exc.message
    rows, total = academic.list_courses(actor, keyword=None, college_id=None,
                                        nature=None, page=1, page_size=100)
    colleges, _ = academic.list_colleges(actor, 1, 20)
    return render(request, "affairs/courses.html", {
        "title": "课程库", "rows": rows, "total": total, "colleges": colleges,
        "keyword": "", "report": report, "err": error,
    })


@router.post("/affairs/courses/{course_id}/delete")
def affairs_delete_course(course_id: str, actor: Actor = Depends(get_actor)):
    require_role(actor, "affairs")
    try:
        academic.delete_course(actor, course_id)
        return RedirectResponse("/affairs/courses?msg=" + quote("课程已停开/删除"), status_code=303)
    except AppError as exc:
        return RedirectResponse("/affairs/courses?err=" + quote(exc.message), status_code=303)


@router.get("/affairs/sections")
def affairs_sections(request: Request, actor: Actor = Depends(get_actor)):
    require_role(actor, "affairs")
    semester = request.query_params.get("semester") or _current_semester(actor)
    status = request.query_params.get("status") or None
    page = _page_no(request)
    page_size = 20
    rows, total = academic.list_sections(actor, semester_id=semester, course_id=None,
                                         keyword=None, status=status, page=page, page_size=page_size)
    semesters = academic.list_semesters(actor)
    teachers = academic.all_teachers(actor)
    return render(request, "affairs/sections.html", {
        "title": "教学班管理", "rows": rows, "total": total, "semesters": semesters,
        "teachers": teachers, "semester": semester, "status": status or "",
        "page": page, "pages": _page_count(total, page_size),
    })


@router.post("/affairs/sections/{section_id}/publish")
def affairs_publish_scores(section_id: int, actor: Actor = Depends(get_actor)):
    require_role(actor, "affairs")
    try:
        n = grade.publish(actor, section_id)
        return RedirectResponse(f"/teacher/sections/{section_id}/scores?msg="
                                + quote(f"已发布 {n} 条成绩"), status_code=303)
    except AppError as exc:
        return RedirectResponse(f"/teacher/sections/{section_id}/scores?err="
                                + quote(exc.message), status_code=303)


@router.post("/affairs/sections/{section_id}/teacher")
def affairs_assign_teacher(section_id: int, actor: Actor = Depends(get_actor),
                           teacher_id: str = Form(...)):
    require_role(actor, "affairs")
    try:
        academic.assign_teacher(actor, section_id, teacher_id)
        return RedirectResponse("/affairs/sections?msg=" + quote("教师已指派"), status_code=303)
    except AppError as exc:
        return RedirectResponse("/affairs/sections?err=" + quote(exc.message), status_code=303)


@router.get("/affairs/semesters")
def affairs_semesters(request: Request, actor: Actor = Depends(get_actor)):
    require_role(actor, "affairs")
    return render(request, "affairs/semesters.html",
                  {"title": "学期管理", "rows": academic.list_semesters(actor)})


@router.post("/affairs/semesters")
def affairs_create_semester(actor: Actor = Depends(get_actor),
                            semester_id: str = Form(...), year: str = Form(...),
                            term: int = Form(...), enroll_start: str = Form(...),
                            enroll_end: str = Form(...), teach_start: str = Form(...),
                            teach_end: str = Form(...)):
    require_role(actor, "affairs")
    try:
        academic.create_semester(actor, _form_model(SemesterIn,
            semester_id=semester_id, year=year, term=term, enroll_start=enroll_start,
            enroll_end=enroll_end, teach_start=teach_start, teach_end=teach_end))
        return RedirectResponse("/affairs/semesters?msg=" + quote("学期已创建"), status_code=303)
    except AppError as exc:
        return RedirectResponse("/affairs/semesters?err=" + quote(exc.message), status_code=303)


@router.post("/affairs/semesters/{semester_id}/current")
def affairs_set_current(semester_id: str, actor: Actor = Depends(get_actor)):
    require_role(actor, "affairs")
    try:
        academic.set_current_semester(actor, semester_id)
        return RedirectResponse("/affairs/semesters?msg=" + quote("当前学期已切换"), status_code=303)
    except AppError as exc:
        return RedirectResponse("/affairs/semesters?err=" + quote(exc.message), status_code=303)


@router.get("/affairs/students")
def affairs_students(request: Request, actor: Actor = Depends(get_actor)):
    require_role(actor, "affairs")
    keyword = request.query_params.get("keyword") or None
    page = _page_no(request)
    page_size = 20
    rows, total = academic.list_students(actor, keyword=keyword, class_no=None,
                                         page=page, page_size=page_size)
    return render(request, "affairs/students.html", {
        "title": "学生名单与导入", "rows": rows, "total": total,
        "keyword": keyword or "", "report": None,
        "page": page, "pages": _page_count(total, page_size),
    })


@router.post("/affairs/students/import")
async def affairs_import_students(request: Request, actor: Actor = Depends(get_actor),
                                  file: UploadFile = File(...)):
    require_role(actor, "affairs")
    data = await file.read()
    report = None
    error = None
    try:
        report = transfer.import_students(actor, file.filename, data)
    except AppError as exc:
        error = exc.message
    rows, total = academic.list_students(actor, keyword=None, class_no=None, page=1, page_size=20)
    return render(request, "affairs/students.html", {
        "title": "学生名单与导入", "rows": rows, "total": total, "keyword": "",
        "report": report, "err": error,
        "page": 1, "pages": _page_count(total, 20),
    })


@router.get("/affairs/plans")
def affairs_plans(request: Request, actor: Actor = Depends(get_actor)):
    require_role(actor, "affairs")
    rows, total = plan_service.list_plans(actor, 1, 100)
    majors, _ = academic.list_majors(actor, None, 1, 100)
    courses = academic.all_courses(actor)
    return render(request, "affairs/plans.html", {
        "title": "培养方案", "rows": rows, "total": total,
        "majors": majors, "courses": courses,
    })


@router.post("/affairs/plans")
def affairs_create_plan(actor: Actor = Depends(get_actor), major_id: str = Form(...),
                        grade: int = Form(...), version: int = Form(1),
                        total_credits: float = Form(...)):
    require_role(actor, "affairs")
    try:
        plan_id = plan_service.create_plan(actor, _form_model(PlanIn,
            major_id=major_id, grade=grade, version=version, total_credits=total_credits))
        return RedirectResponse("/affairs/plans?msg=" + quote(f"方案已创建 #{plan_id}"),
                                status_code=303)
    except AppError as exc:
        return RedirectResponse("/affairs/plans?err=" + quote(exc.message), status_code=303)


@router.post("/affairs/plans/{plan_id}/courses")
def affairs_add_plan_course(plan_id: int, actor: Actor = Depends(get_actor),
                            course_id: str = Form(...), term: int = Form(...),
                            attribute: str = Form(...), credit: float = Form(...)):
    require_role(actor, "affairs")
    try:
        plan_service.add_course(actor, plan_id, _form_model(PlanCourseIn,
            course_id=course_id, term=term, attribute=attribute, credit=credit))
        return RedirectResponse("/affairs/plans?msg=" + quote("课程已加入方案"), status_code=303)
    except AppError as exc:
        return RedirectResponse("/affairs/plans?err=" + quote(exc.message), status_code=303)


@router.post("/affairs/plans/{plan_id}/publish")
def affairs_publish_plan(plan_id: int, actor: Actor = Depends(get_actor)):
    require_role(actor, "affairs")
    try:
        plan_service.publish(actor, plan_id)
        return RedirectResponse("/affairs/plans?msg=" + quote("方案已生效"), status_code=303)
    except AppError as exc:
        return RedirectResponse("/affairs/plans?err=" + quote(exc.message), status_code=303)


# ---------------- 统计 ----------------
@router.get("/stats/courses")
def stats_courses(request: Request, actor: Actor = Depends(get_actor)):
    semester = request.query_params.get("semester") or _current_semester(actor)
    college = request.query_params.get("college") or None
    data = stats_service.course_stats(actor, semester, college)
    semesters = academic.list_semesters(actor)
    colleges, _ = academic.list_colleges(actor, 1, 20)
    distribution = data.get("distribution") or []
    all_rows = data.get("rows") or []
    total_rows = len(all_rows)
    page = _page_no(request)
    page_size = 20
    pages = _page_count(total_rows, page_size)
    page = min(page, pages)
    table_rows = all_rows[(page - 1) * page_size: page * page_size]
    import json
    chart_json = json.dumps({
        "tooltip": {"trigger": "axis"},
        "grid": {"left": 40, "right": 20, "top": 30, "bottom": 30},
        "xAxis": {"type": "category", "data": [d.get("分数段") for d in distribution]},
        "yAxis": {"type": "value", "name": "人数"},
        "series": [{"type": "bar", "data": [d.get("人数") for d in distribution],
                    "itemStyle": {"color": "#1f5fad"}, "barMaxWidth": 48}],
    }, ensure_ascii=False)
    return render(request, "stats/courses.html", {
        "title": "课程统计", "data": data, "semesters": semesters,
        "colleges": colleges, "semester": semester, "college": college or "",
        "chart_json": chart_json,
        "table_rows": table_rows, "total_rows": total_rows,
        "page": page, "pages": pages,
    })


@router.get("/stats/colleges")
def stats_colleges(request: Request, actor: Actor = Depends(get_actor)):
    semester = request.query_params.get("semester") or _current_semester(actor)
    college = request.query_params.get("college") or (actor.college_id or "C001")
    data = stats_service.drill_college(actor, college, semester)
    semesters = academic.list_semesters(actor)
    colleges, _ = academic.list_colleges(actor, 1, 20)
    return render(request, "stats/colleges.html", {
        "title": "学院钻取", "data": data, "semesters": semesters,
        "colleges": colleges, "semester": semester, "college": college,
    })


@router.get("/stats/teachers")
def stats_teachers(request: Request, actor: Actor = Depends(get_actor)):
    semester = request.query_params.get("semester") or _current_semester(actor)
    all_rows = stats_service.teacher_workload(actor, semester)
    total = len(all_rows)
    page = _page_no(request)
    page_size = 20
    pages = _page_count(total, page_size)
    page = min(page, pages)
    rows = all_rows[(page - 1) * page_size: page * page_size]
    semesters = academic.list_semesters(actor)
    return render(request, "stats/teachers.html", {
        "title": "教师工作量", "rows": rows, "total": total,
        "semesters": semesters, "semester": semester,
        "page": page, "pages": pages,
    })


@router.get("/affairs/stats")
def affairs_stats(actor: Actor = Depends(get_actor)):
    return RedirectResponse("/stats/courses", status_code=303)


# ---------------- 审计 ----------------
@router.get("/audit/logs")
def audit_logs(request: Request, actor: Actor = Depends(get_actor)):
    require_role(actor, "auditor")
    module = request.query_params.get("module") or None
    result = request.query_params.get("result") or None
    page = _page_no(request)
    page_size = 20
    rows, total = audit.search(actor, account_id=None, module=module, action=None,
                               start=None, end=None, result=result, page=page, page_size=page_size)
    return render(request, "audit/logs.html", {
        "title": "操作日志", "rows": rows, "total": total,
        "module": module or "", "result": result or "",
        "page": page, "pages": _page_count(total, page_size),
    })


@router.get("/audit/login-logs")
def audit_login_logs(request: Request, actor: Actor = Depends(get_actor)):
    require_role(actor, "auditor")
    username = request.query_params.get("username") or None
    result = request.query_params.get("result") or None
    start_raw = request.query_params.get("start") or None
    end_raw = request.query_params.get("end") or None
    start = end = None
    if start_raw:
        try:
            start = datetime.strptime(start_raw, "%Y-%m-%d")
        except ValueError:
            start = None
    if end_raw:
        try:
            end = datetime.strptime(end_raw, "%Y-%m-%d").replace(hour=23, minute=59, second=59)
        except ValueError:
            end = None
    try:
        page = max(1, int(request.query_params.get("page") or 1))
    except ValueError:
        page = 1
    page_size = 20
    rows, total = audit.login_logs(actor, username=username, result=result,
                                   start=start, end=end, page=page, page_size=page_size)
    pages = (total + page_size - 1) // page_size
    return render(request, "audit/login_logs.html", {
        "title": "登录日志", "rows": rows, "total": total,
        "username": username or "", "result": result or "",
        "start": start_raw or "", "end": end_raw or "",
        "page": page, "pages": pages,
    })


@router.get("/audit/stats")
def audit_stats(request: Request, actor: Actor = Depends(get_actor)):
    require_role(actor, "auditor")
    data = audit.stats(actor, 7)
    import json
    modules = data.get("modules") or []
    chart_json = json.dumps({
        "tooltip": {"trigger": "item"},
        "series": [{"type": "pie", "radius": ["40%", "68%"],
                    "data": [{"name": m.get("模块"), "value": m.get("次数")} for m in modules]}],
    }, ensure_ascii=False)
    return render(request, "audit/stats.html",
                  {"title": "审计统计", "data": data, "chart_json": chart_json})


# ---------------- 管理员 ----------------
@router.get("/admin/users")
def admin_users(request: Request, actor: Actor = Depends(get_actor)):
    require_role(actor, "sysadmin")
    page = _page_no(request)
    page_size = 20
    rows, total = auth.list_users(actor, keyword=request.query_params.get("keyword"),
                                  status=None, person_type=None, page=page, page_size=page_size)
    roles = auth.list_roles(actor)
    return render(request, "admin/users.html", {
        "title": "账号管理", "rows": rows, "total": total, "roles": roles,
        "keyword": request.query_params.get("keyword") or "",
        "page": page, "pages": _page_count(total, page_size),
    })


@router.post("/admin/users/{account_id}/approve")
def admin_approve_user(account_id: int, actor: Actor = Depends(get_actor),
                       approve: str = Form("1")):
    require_role(actor, "sysadmin")
    try:
        auth.approve_user(actor, account_id, approve == "1")
        return RedirectResponse("/admin/users?msg=" + quote("账号状态已更新"), status_code=303)
    except AppError as exc:
        return RedirectResponse("/admin/users?err=" + quote(exc.message), status_code=303)


@router.post("/admin/users/{account_id}/roles")
def admin_assign_role(account_id: int, actor: Actor = Depends(get_actor),
                      role: str = Form(...), action: str = Form("grant"),
                      scope_type: str = Form("GLOBAL"), scope_value: str = Form("0")):
    require_role(actor, "sysadmin")
    try:
        auth.assign_role(actor, account_id, role, action, scope_type, scope_value)
        return RedirectResponse("/admin/users?msg=" + quote("角色已更新"), status_code=303)
    except AppError as exc:
        return RedirectResponse("/admin/users?err=" + quote(exc.message), status_code=303)


@router.get("/admin/roles")
def admin_roles(request: Request, actor: Actor = Depends(get_actor)):
    require_role(actor, "sysadmin")
    return render(request, "admin/roles.html",
                  {"title": "角色权限矩阵", "rows": auth.list_roles(actor)})


# ---------------- 助手 / 检索 / 个人中心 ----------------
@router.get("/assistant")
def assistant(request: Request, actor: Actor = Depends(get_actor)):
    return render(request, "assistant/index.html", {
        "title": "智能助手", "examples": nlq.examples(), "answer": None,
    })


@router.post("/assistant/query")
def assistant_query(request: Request, actor: Actor = Depends(get_actor),
                    text: str = Form(...)):
    answer = None
    error = None
    try:
        answer = nlq.ask(actor, text)
    except AppError as exc:
        error = exc.message
    return render(request, "assistant/index.html", {
        "title": "智能助手", "examples": nlq.examples(), "answer": answer,
        "text": text, "err": error,
    })


@router.get("/search")
def search_page(request: Request, actor: Actor = Depends(get_actor)):
    keyword = request.query_params.get("keyword") or None
    college = request.query_params.get("college") or None
    nature = request.query_params.get("nature") or None
    rows = total = 0
    if keyword or college or nature:
        page = _page_no(request)
        page_size = 20
        rows, total = search_service.search(
            actor, keyword=keyword, college_id=college, nature=nature,
            semester_id=None, sort=None, page=page, page_size=page_size)
        pages = _page_count(total, page_size)
        if page > pages:
            page = pages
            rows, total = search_service.search(
                actor, keyword=keyword, college_id=college, nature=nature,
                semester_id=None, sort=None, page=page, page_size=page_size)
    else:
        page = 1
        pages = 1
        page_size = 20
    colleges, _ = academic.list_colleges(actor, 1, 20)
    return render(request, "search/index.html", {
        "title": "全局检索", "rows": rows, "total": total, "keyword": keyword or "",
        "college": college or "", "nature": nature or "", "colleges": colleges,
        "page": page, "pages": pages, "page_size": page_size,
    })


@router.get("/search/compare")
def search_compare(request: Request, actor: Actor = Depends(get_actor)):
    ids = [x.strip() for x in (request.query_params.get("course_ids") or "").split(",") if x.strip()]
    compare_rows = search_service.compare(actor, ids, None) if ids else []
    colleges, _ = academic.list_colleges(actor, 1, 20)
    return render(request, "search/index.html", {
        "title": "全局检索", "rows": [], "total": 0, "keyword": "",
        "college": "", "nature": "", "colleges": colleges,
        "compare_rows": compare_rows,
    })


@router.get("/profile")
def profile(request: Request, actor: Actor = Depends(get_actor)):
    return render(request, "profile.html",
                  {"title": "个人中心", "me": auth.me(actor)})


@router.post("/profile/password")
def change_password(request: Request, actor: Actor = Depends(get_actor),
                    old_password: str = Form(...), new_password: str = Form(...)):
    try:
        auth.change_password(actor, old_password, new_password)
    except AppError as exc:
        return RedirectResponse("/profile?err=" + quote(exc.message), status_code=303)
    response = RedirectResponse("/login?msg=" + quote("密码已修改，请重新登录"), status_code=303)
    clear_auth_cookies(response)
    return response


@router.post("/profile/role")
def switch_role(request: Request, actor: Actor = Depends(get_actor), role: str = Form(...)):
    try:
        result = auth.switch_role(actor, role)
    except AppError as exc:
        return RedirectResponse("/profile?err=" + quote(exc.message), status_code=303)
    response = RedirectResponse("/", status_code=303)
    set_auth_cookies(response, result.token, result.csrf)
    return response
