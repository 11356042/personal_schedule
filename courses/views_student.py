import json

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Q, Count
from django.http import JsonResponse
from django.shortcuts import render

from login.decorators import role_required

from .models import (
    Announcement, CommunityPost, Course, CourseSchedule, Enrollment,
    Semester, WithdrawalRequest,
)
from .utils import (
    ENROLL_CREDIT_MAX,
    ENROLL_CREDIT_MIN,
    WITHDRAWAL_MIN_CREDITS,
    build_week_grid,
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


@role_required("student")
def student_dashboard(request):
    profile = _profile_data(request.user)
    semester = Semester.objects.filter(is_current=True).first()

    active = Enrollment.objects.filter(
        student=request.user, status="enrolled"
    ).select_related("course").prefetch_related("course__schedules", "course__teacher")
    total_credits = sum(e.course.credits for e in active)

    open_success_ids = [c.id for c in Course.objects.filter(is_open=True) if c.is_open_success]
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
    open_success_ids = [
        c.id for c in Course.objects.filter(is_open=True).annotate(
            _cnt=Count("enrollments")
        ) if c.is_open_success
    ]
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
        ).annotate(_cnt=Count("enrollments")).prefetch_related("schedules", "teacher")
        grid = build_week_grid([c for c in courses if c.is_open_success])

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
def community(request):
    posts = CommunityPost.objects.select_related("course").all()[:100]
    return render(request, "student_community.html", {
        "posts": posts,
        "courses": Course.objects.all().order_by("name"),
    })


@login_required
def api_course_list(request):
    try:
        role = request.user.profile.role
    except Exception:
        return JsonResponse({"錯誤訊息": "您沒有權限存取此功能"}, status=403)
    if role != "student":
        return JsonResponse({"錯誤訊息": "您沒有權限存取此功能"}, status=403)

    q = request.GET.get("q", "").strip()
    status = request.GET.get("status", "all")
    course_type = request.GET.get("course_type", "")

    courses = Course.objects.filter(is_open=True).select_related("teacher")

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
        note = ""
        if full:
            note = "已額滿"
        elif not c.is_open_success:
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
            "is_open_success": c.is_open_success,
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
        role = request.user.profile.role
    except Exception:
        return JsonResponse({"錯誤訊息": "您沒有權限存取此功能"}, status=403)
    if role not in ("student", "teacher"):
        return JsonResponse({"錯誤訊息": "您沒有權限存取此功能"}, status=403)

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


@login_required
def api_enroll(request):
    try:
        role = request.user.profile.role
    except Exception:
        return JsonResponse({"錯誤訊息": "您沒有權限存取此功能"}, status=403)
    if role != "student":
        return JsonResponse({"錯誤訊息": "您沒有權限存取此功能"}, status=403)

    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    try:
        data = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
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

        if not course.is_open:
            return JsonResponse({"錯誤訊息": "此課程未開放選課"}, status=400)

        if Enrollment.objects.filter(
            student=request.user, course=course, status="enrolled"
        ).exists():
            return JsonResponse({"錯誤訊息": "您已加選過這門課"}, status=409)

        if course.enrolled_count >= course.capacity:
            return JsonResponse({"錯誤訊息": "這門課已額滿，無法加選"}, status=409)

        my_enrollments = Enrollment.objects.filter(
            student=request.user, status="enrolled"
        ).select_related("course")
        my_total = sum(e.course.credits for e in my_enrollments)
        if my_total + course.credits > ENROLL_CREDIT_MAX:
            return JsonResponse({
                "錯誤訊息": f"加選後總學分將超過上限 {ENROLL_CREDIT_MAX:g} 學分（目前 {my_total:g} ＋ 本課程 {course.credits:g}）"
            }, status=400)

        my_slots = set()
        for e in my_enrollments:
            for s in e.course.schedules.all():
                my_slots.add((s.weekday, s.period))

        for s in course.schedules.all():
            if (s.weekday, s.period) in my_slots:
                conflict = Enrollment.objects.filter(
                    student=request.user,
                    status="enrolled",
                    course__schedules__weekday=s.weekday,
                    course__schedules__period=s.period,
                ).select_related("course").first()
                conflict_name = conflict.course.name if conflict else "其他課程"
                return JsonResponse({
                    "錯誤訊息": f"時段衝堂：與「{conflict_name}」（{format_schedule([s])}）衝突"
                }, status=409)

        Enrollment.objects.create(student=request.user, course=course)

    return JsonResponse({"message": f"加選成功：{course.name}"})


@login_required
def api_drop(request):
    try:
        role = request.user.profile.role
    except Exception:
        return JsonResponse({"錯誤訊息": "您沒有權限存取此功能"}, status=403)
    if role != "student":
        return JsonResponse({"錯誤訊息": "您沒有權限存取此功能"}, status=403)

    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    try:
        data = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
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


@login_required
def api_community_posts(request):
    try:
        role = request.user.profile.role
    except Exception:
        return JsonResponse({"錯誤訊息": "您沒有權限存取此功能"}, status=403)
    if role != "student":
        return JsonResponse({"錯誤訊息": "此區僅開放學生使用"}, status=403)

    if request.method == "GET":
        posts = []
        for p in CommunityPost.objects.select_related("course").all()[:100]:
            posts.append({
                "id": p.id,
                "content": p.content,
                "course_name": p.course.name if p.course else "",
                "created_at": p.created_at.strftime("%Y-%m-%d %H:%M"),
                "mine": p.student_id == request.user.id,
            })
        return JsonResponse({"posts": posts})

    if request.method == "POST":
        try:
            data = json.loads(request.body or b"{}")
        except (json.JSONDecodeError, UnicodeDecodeError):
            return JsonResponse({"錯誤訊息": "無效的請求內容"}, status=400)

        content = (data.get("content") or "").strip()
        if not content:
            return JsonResponse({"錯誤訊息": "發文內容不可空白"}, status=400)
        if len(content) > 500:
            return JsonResponse({"錯誤訊息": "發文內容上限 500 字"}, status=400)

        course = None
        course_id = data.get("course_id")
        if course_id:
            course = Course.objects.filter(id=course_id).first()

        post = CommunityPost.objects.create(
            student=request.user, course=course, content=content
        )
        return JsonResponse({"message": "發文成功", "id": post.id})

    if request.method == "DELETE":
        try:
            data = json.loads(request.body or b"{}")
        except (json.JSONDecodeError, UnicodeDecodeError):
            return JsonResponse({"錯誤訊息": "無效的請求內容"}, status=400)

        post_id = data.get("post_id")
        deleted, _ = CommunityPost.objects.filter(
            id=post_id, student=request.user
        ).delete()
        if not deleted:
            return JsonResponse({"錯誤訊息": "只能刪除自己的貼文"}, status=403)
        return JsonResponse({"message": "已刪除"})

    return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)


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

    try:
        data = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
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

    reason = (data.get("reason") or "").strip()[:200]
    WithdrawalRequest.objects.create(enrollment=enrollment, reason=reason)
    return JsonResponse({"message": f"已送出停修申請：{enrollment.course.name}"})