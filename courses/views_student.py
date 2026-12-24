import json

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q, Count
from django.http import JsonResponse
from django.shortcuts import render

from config.api_utils import parse_json_body
from login.decorators import role_required

from .models import (
    Announcement, Course, CourseSchedule, Enrollment,
    Semester, WithdrawalRequest,
)
from .utils import (
    ENROLL_CREDIT_MAX,
    ENROLL_CREDIT_MIN,
    WITHDRAWAL_MIN_CREDITS,
    build_week_grid,
    enrollment_error,
    format_schedule,
    teacher_name_of,
)

ENROLL_ANNOUNCEMENTS = [
    "選課採先選先贏，人數達上限後該課程即鎖定，無法再額外加選。",
    "同一時段（衝堂）的課程無法同時加選，系統將於送出時擋下並提示。",
    "每門課不得重複加選；退選後可重新加選，名額以當下的剩餘名額為準。",
    "僅顯示已達開課門檻（開課成功）的課程於課表中；未達門檻之課程仍可檢視與加選。",
]


def _profile_data(user):
    profile = getattr(user, "profile", None)
    return {
        "real_name": (profile.real_name if profile else "") or user.username,
        "student_id": profile.student_id if profile and profile.student_id else "",
        "class_name": (
            profile.school_class.name
            if profile and profile.school_class else ""
        ),
    }


def _open_success_course_ids():
    courses = Course.objects.filter(is_open=True).annotate(
        _enrolled_count=Count(
            "enrollments", filter=Q(enrollments__status="enrolled")
        )
    )
    return [
        course.id
        for course in courses
        if course._enrolled_count >= course.min_open
    ]


@role_required("student")
def student_dashboard(request):
    profile = _profile_data(request.user)
    semester = Semester.objects.filter(is_current=True).first()

    active = Enrollment.objects.filter(
        student=request.user, status="enrolled"
    ).select_related("course").prefetch_related("course__schedules", "course__teacher")
    total_credits = sum(e.course.credits for e in active)

    open_success_ids = _open_success_course_ids()
    weekly = build_week_grid([e.course for e in active if e.course_id in open_success_ids])

    announcements = Announcement.objects.all()[:5]

    return render(request, "student_dashboard.html", {
        "profile": profile,
        "semester": semester,
        "total_credits": total_credits,
        "course_count": len(active),
        "weekly_json": json.dumps({f"{k[0]}-{k[1]}": v for k, v in weekly.items()}, ensure_ascii=False),
        "announcements": announcements,
    })


@role_required("student")
def course_hall(request):
    semester = Semester.objects.filter(is_current=True).first()
    return render(request, "student_selection.html", {
        "credit_min": ENROLL_CREDIT_MIN,
        "credit_max": ENROLL_CREDIT_MAX,
        "announcements": ENROLL_ANNOUNCEMENTS,
        "semester_label": semester.label if semester else None,
    })


@role_required("student")
def my_timetable(request):
    open_success_ids = _open_success_course_ids()
    enrollments = Enrollment.objects.filter(
        student=request.user, course_id__in=open_success_ids
    ).select_related("course").prefetch_related("course__schedules", "course__teacher")

    weekly = build_week_grid([e.course for e in enrollments])
    total_credits = sum(e.course.credits for e in enrollments)

    return render(request, "student_my_timetable.html", {
        "weekly_json": json.dumps({f"{k[0]}-{k[1]}": v for k, v in weekly.items()}, ensure_ascii=False),
        "total_credits": total_credits,
    })


@role_required("student")
def enrolled_list(request):
    enrollments = (
        Enrollment.objects.filter(student=request.user)
        .select_related("course", "course__teacher")
        .order_by("-created_at")
    )
    course_list = []
    for e in enrollments:
        c = e.course
        if not c.is_open:
            status, status_class = "已關閉選課", "closed"
        elif c.is_open_success:
            status, status_class = "開課成功", "open"
        else:
            status, status_class = "未達開課門檻", "pending"
        course_list.append({
            "id": c.id,
            "name": c.name,
            "credits": c.credits,
            "course_type": c.get_course_type_display(),
            "teacher_name": teacher_name_of(c),
            "location": c.location,
            "status": status,
            "status_class": status_class,
        })

    total_credits = sum(e.course.credits for e in enrollments)
    return render(request, "student_enrolled.html", {
        "course_list": course_list,
        "total_credits": total_credits,
        "credit_min": ENROLL_CREDIT_MIN,
        "credit_max": ENROLL_CREDIT_MAX,
    })


@role_required("student")
def teacher_timetable(request):
    teachers = (
        Course.objects.exclude(teacher=None)
        .values_list("teacher__username", flat=True)
        .distinct()
        .order_by("teacher__username")
    )
    teacher_map = {}
    from django.contrib.auth.models import User
    for u in User.objects.filter(username__in=teachers):
        teacher_map[u.username] = teacher_name_of_by_user(u)

    selected = request.GET.get("teacher", "").strip()
    grid = None
    if selected:
        courses = Course.objects.filter(
            teacher__username=selected, is_open=True
        ).annotate(
            _cnt=Count("enrollments", filter=Q(enrollments__status="enrolled"))
        ).prefetch_related("schedules", "teacher")
        grid = build_week_grid([
            c for c in courses if c._cnt >= c.min_open
        ])

    return render(request, "student_teacher_timetable.html", {
        "teachers": [(t, teacher_map.get(t, t)) for t in teachers],
        "selected": selected,
        "selected_name": teacher_map.get(selected, selected) if selected else "",
        "weekly_json": json.dumps({f"{k[0]}-{k[1]}": v for k, v in (grid or {}).items()}, ensure_ascii=False),
    })


def teacher_name_of_by_user(user):
    try:
        return user.profile.real_name or user.username
    except Exception:
        return user.username


@role_required("student")
def api_course_list(request):

    q = request.GET.get("q", "").strip()
    status = request.GET.get("status", "all")
    course_type = request.GET.get("course_type", "")

    courses = Course.objects.filter(is_open=True).select_related(
        "teacher", "teacher__profile"
    ).prefetch_related("schedules")

    if q:
        courses = courses.filter(
            Q(name__icontains=q) |
            Q(teacher__profile__real_name__icontains=q)
        )

    if course_type in ("required", "elective"):
        courses = courses.filter(course_type=course_type)

    if status == "enrolled":
        enrolled_ids = Enrollment.objects.filter(
            student=request.user, status="enrolled"
        ).values_list("course_id", flat=True)
        courses = courses.filter(id__in=enrolled_ids)
    elif status == "open":
        enrolled_ids = Enrollment.objects.filter(
            student=request.user, status="enrolled"
        ).values_list("course_id", flat=True)
        courses = courses.exclude(id__in=enrolled_ids)

    courses = courses.annotate(
        num_enrolled=Count("enrollments", filter=Q(enrollments__status="enrolled"))
    )

    enrolled_set = set(Enrollment.objects.filter(
        student=request.user, status="enrolled"
    ).values_list("course_id", flat=True))

    result = []
    for c in courses:
        full = c.num_enrolled >= c.capacity
        is_open_success = c.num_enrolled >= c.min_open
        note = ""
        if full:
            note = "已額滿"
        elif not is_open_success:
            note = "未達開課門檻"

        result.append({
            "id": c.id,
            "name": c.name,
            "teacher_name": teacher_name_of(c),
            "credits": c.credits,
            "course_type": c.get_course_type_display(),
            "group_name": c.group_name,
            "location": c.location,
            "capacity": c.capacity,
            "enrolled_count": c.num_enrolled,
            "full": full,
            "is_open_success": is_open_success,
            "note": note,
            "schedules": [{"weekday": s.weekday, "period": s.period} for s in c.schedules.all()],
            "enrolled": c.id in enrolled_set,
        })

    my_total_credits = sum(
        e.course.credits
        for e in Enrollment.objects.filter(
            student=request.user, status="enrolled"
        ).select_related("course")
    )

    return JsonResponse({
        "courses": result,
        "message": f"共 {len(result)} 門課",
        "total_credits": my_total_credits,
        "credit_max": ENROLL_CREDIT_MAX,
    })


@login_required
def api_course_syllabus(request, course_id):

    try:
        course = Course.objects.get(id=course_id)
    except Course.DoesNotExist:
        return JsonResponse({"錯誤訊息": "課程不存在"}, status=404)

    return JsonResponse({
        "name": course.name,
        "teacher_name": teacher_name_of(course),
        "location": course.location,
        "credits": course.credits,
        "syllabus": course.syllabus,
    })


@role_required("student")
def api_enroll(request):
    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    data = parse_json_body(request)
    if data is None:
        return JsonResponse({"錯誤訊息": "無效的請求內容"}, status=400)

    course_id = data.get("course_id")
    if not course_id:
        return JsonResponse({"錯誤訊息": "缺少 course_id"}, status=400)

    semester = Semester.objects.filter(is_current=True).first()
    if not (semester and semester.enrollment_open):
        return JsonResponse({"錯誤訊息": "目前非選課期間，選課系統已鎖定"}, status=403)

    with transaction.atomic():
        try:
            course = Course.objects.select_for_update().get(id=course_id)
        except Course.DoesNotExist:
            return JsonResponse({"錯誤訊息": "課程不存在"}, status=404)

        error = enrollment_error(request.user, course)
        if error:
            message, status = error
            return JsonResponse({"錯誤訊息": message}, status=status)

        Enrollment.objects.update_or_create(
            student=request.user,
            course=course,
            defaults={"status": "enrolled"},
        )

    return JsonResponse({"message": f"加選成功：{course.name}"})


@role_required("student")
def api_drop(request):
    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    data = parse_json_body(request)
    if data is None:
        return JsonResponse({"錯誤訊息": "無效的請求內容"}, status=400)

    course_id = data.get("course_id")
    if not course_id:
        return JsonResponse({"錯誤訊息": "缺少 course_id"}, status=400)

    semester = Semester.objects.filter(is_current=True).first()
    if not (semester and semester.enrollment_open):
        return JsonResponse({"錯誤訊息": "目前非選課期間，選課系統已鎖定"}, status=403)

    try:
        enrollment = Enrollment.objects.get(student=request.user, course_id=course_id, status="enrolled")
    except Enrollment.DoesNotExist:
        return JsonResponse({"錯誤訊息": "您還沒有加選這門課"}, status=400)

    course_name = enrollment.course.name
    enrollment.delete()

    return JsonResponse({"message": f"退選成功：{course_name}"})


@role_required("student")
def withdrawal_page(request):
    from django.utils import timezone

    semester = Semester.objects.filter(is_current=True).first()
    deadline = semester.withdrawal_deadline if semester else None
    deadline_passed = bool(deadline and timezone.localdate() > deadline)

    enrollments = Enrollment.objects.filter(
        student=request.user, status="enrolled"
    ).select_related("course").prefetch_related("course__schedules").order_by("course__name")
    total_credits = sum(e.course.credits for e in enrollments)

    pending_course_ids = set(WithdrawalRequest.objects.filter(
        enrollment__student=request.user, status="pending"
    ).values_list("enrollment_id", flat=True))

    course_list = []
    for e in enrollments:
        course_list.append({
            "enrollment_id": e.id,
            "course_id": e.course.id,
            "name": e.course.name,
            "credits": e.course.credits,
            "schedule_text": format_schedule(e.course.schedules.all()) or "無時段",
            "pending": e.id in pending_course_ids,
            "would_total": total_credits - e.course.credits,
        })

    requests = WithdrawalRequest.objects.filter(
        enrollment__student=request.user
    ).select_related("enrollment__course").order_by("-requested_at")[:20]

    return render(request, "student_withdrawal.html", {
        "semester": semester,
        "deadline": deadline,
        "deadline_passed": deadline_passed,
        "total_credits": total_credits,
        "min_credits": WITHDRAWAL_MIN_CREDITS,
        "course_list": course_list,
        "requests": requests,
    })


@role_required("student")
def api_withdrawal_request(request):
    from django.utils import timezone

    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    data = parse_json_body(request)
    if data is None:
        return JsonResponse({"錯誤訊息": "無效的請求內容"}, status=400)

    enrollment_id = data.get("enrollment_id")
    if not enrollment_id:
        return JsonResponse({"錯誤訊息": "缺少 enrollment_id"}, status=400)

    semester = Semester.objects.filter(is_current=True).first()
    deadline = semester.withdrawal_deadline if semester else None
    if deadline and timezone.localdate() > deadline:
        return JsonResponse({"錯誤訊息": "已超過停修申請期限"}, status=403)

    try:
        enrollment = Enrollment.objects.select_related("course").get(
            id=enrollment_id, student=request.user, status="enrolled"
        )
    except Enrollment.DoesNotExist:
        return JsonResponse({"錯誤訊息": "找不到可停修的選課紀錄"}, status=404)

    if WithdrawalRequest.objects.filter(enrollment=enrollment, status="pending").exists():
        return JsonResponse({"錯誤訊息": "這門課已有審核中的停修申請"}, status=409)

    pending_ids = set(WithdrawalRequest.objects.filter(
        enrollment__student=request.user, status="pending"
    ).values_list("enrollment_id", flat=True))
    active_credits = sum(
        e.course.credits
        for e in Enrollment.objects.filter(
            student=request.user, status="enrolled"
        ).select_related("course")
        if e.id not in pending_ids
    )
    after = active_credits - enrollment.course.credits
    if after < WITHDRAWAL_MIN_CREDITS:
        return JsonResponse({
            "錯誤訊息": f"停修後總學分將剩 {after:g}，低於最低下限 {WITHDRAWAL_MIN_CREDITS:g} 學分"
        }, status=400)

    reason = (data.get("reason") or "").strip()
    if not reason:
        return JsonResponse({"錯誤訊息": "請填寫停修原因"}, status=400)
    if len(reason) > 500:
        return JsonResponse({"錯誤訊息": "停修原因最多 500 字"}, status=400)
    WithdrawalRequest.objects.create(enrollment=enrollment, reason=reason)
    return JsonResponse({"message": f"已送出停修申請：{enrollment.course.name}"})


@role_required("student")
def api_withdrawal_cancel(request):
    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    data = parse_json_body(request)
    if data is None:
        return JsonResponse({"錯誤訊息": "無效的請求內容"}, status=400)

    request_id = data.get("request_id")
    if not request_id:
        return JsonResponse({"錯誤訊息": "缺少 request_id"}, status=400)

    try:
        withdrawal = WithdrawalRequest.objects.select_related(
            "enrollment__course"
        ).get(
            id=request_id,
            enrollment__student=request.user,
            status="pending",
        )
    except WithdrawalRequest.DoesNotExist:
        return JsonResponse({"錯誤訊息": "找不到可撤回的審核中申請"}, status=404)

    course_name = withdrawal.enrollment.course.name
    withdrawal.delete()
    return JsonResponse({"message": f"已撤回停修申請：{course_name}"})