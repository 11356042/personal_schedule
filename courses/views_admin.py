from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import Q, Count
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone

from config.api_utils import parse_json_body

from login.decorators import role_required
from login.models import UserProfile

from .models import Course, CourseSchedule, Enrollment, Semester, WithdrawalRequest
from .utils import enrollment_error, teacher_name_of


def _validate_credits(credits):
    if credits is None or isinstance(credits, bool) or not isinstance(credits, (int, float)):
        return False
    return 0.5 <= float(credits) <= 5.0


@role_required("admin")
def admin_panel(request):
    semester = Semester.objects.filter(is_current=True).first()

    courses = Course.objects.annotate(
        num_enrolled=Count("enrollments", filter=Q(enrollments__status="enrolled"))
    ).select_related(
        "teacher", "teacher__profile"
    ).prefetch_related("schedules")

    course_overview = []
    open_success_count = 0
    for c in courses:
        is_open_success = c.is_open and c.num_enrolled >= c.min_open
        if is_open_success:
            open_success_count += 1
        course_overview.append({
            "id": c.id,
            "course_code": c.course_code,
            "name": c.name,
            "teacher_name": teacher_name_of(c),
            "enrolled_count": c.num_enrolled,
            "capacity": c.capacity,
            "min_open": c.min_open,
            "is_open_success": is_open_success,
        })

    role_counts = {"student": 0, "teacher": 0, "admin": 0}
    for p in UserProfile.objects.all():
        if p.role in role_counts:
            role_counts[p.role] += 1

    return render(request, "admin_panel.html", {
        "semester": semester,
        "course_count": Course.objects.count(),
        "elective_count": Course.objects.filter(course_type="elective").count(),
        "open_success_count": open_success_count,
        "not_open_count": Course.objects.count() - open_success_count,
        "student_count": role_counts["student"],
        "teacher_count": role_counts["teacher"],
        "admin_count": role_counts["admin"],
        "user_count": User.objects.count(),
        "enroll_count": Enrollment.objects.filter(status="enrolled").count(),
        "withdrawn_count": Enrollment.objects.filter(status="withdrawn").count(),
        "pending_withdrawal_count": WithdrawalRequest.objects.filter(status="pending").count(),
        "course_overview": course_overview,
    })


@role_required("admin")
def api_semester_enrollment_toggle(request):
    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    data = _parse_body(request)
    if data is None:
        return JsonResponse({"錯誤訊息": "無效的請求內容"}, status=400)

    if "open" not in data:
        return JsonResponse({"錯誤訊息": "缺少 open 引數"}, status=400)

    semester = Semester.objects.filter(is_current=True).first()
    if not semester:
        return JsonResponse({"錯誤訊息": "尚無作用中學期"}, status=404)

    semester.enrollment_open = bool(data["open"])
    semester.save()
    state = "開放" if semester.enrollment_open else "鎖定"
    return JsonResponse({
        "message": f"選課系統已{state}",
        "enrollment_open": semester.enrollment_open,
    })


@role_required("admin")
def admin_courses(request):
    courses = Course.objects.annotate(
        num_enrolled=Count("enrollments", filter=Q(enrollments__status="enrolled"))
    ).select_related("teacher").prefetch_related("schedules")

    teachers = []
    for p in UserProfile.objects.select_related("user").filter(role="teacher"):
        teachers.append({"id": p.user_id, "name": p.real_name or p.user.username})
    teachers.sort(key=lambda t: t["name"])

    return render(request, "admin_courses.html", {"courses": courses, "teachers": teachers})


@role_required("admin")
def admin_users(request):
    from login.models import SchoolClass
    profiles = UserProfile.objects.select_related("user", "school_class").all()
    classes = SchoolClass.objects.select_related("department").order_by("name")
    return render(request, "admin_users.html", {"profiles": profiles, "classes": classes})


@role_required("admin")
def admin_enrollments(request):
    courses = Course.objects.select_related("teacher").order_by("course_code")
    course_list = []
    for c in courses:
        course_list.append({
            "id": c.id,
            "course_code": c.course_code,
            "name": c.name,
            "teacher_name": teacher_name_of(c),
        })
    from login.models import SchoolClass
    classes = SchoolClass.objects.select_related("department").order_by("name")
    return render(request, "admin_enrollments.html", {
        "course_list": course_list,
        "classes": classes,
    })


def _parse_body(request):
    return parse_json_body(request)


def _validate_strong_password(password):
    if not password or len(password) < 8 or len(password) > 50:
        return False
    if not any(c.isupper() for c in password):
        return False
    if not any(c.islower() for c in password):
        return False
    if not any(c.isdigit() for c in password):
        return False
    return True


@role_required("admin")
def api_course_create(request):
    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    data = _parse_body(request)
    if data is None:
        return JsonResponse({"錯誤訊息": "無效的請求內容"}, status=400)

    course_code = data.get("course_code", "").strip()
    name = data.get("name", "").strip()
    credits = data.get("credits")
    capacity = data.get("capacity")
    teacher_id = data.get("teacher_id")
    is_open = data.get("is_open", True)
    course_type = data.get("course_type", "elective")
    group_name = (data.get("group_name") or "").strip()
    location = (data.get("location") or "").strip()
    min_open = data.get("min_open", 1)
    syllabus = data.get("syllabus", "")
    schedules = data.get("schedules", [])

    if not course_code or not name:
        return JsonResponse({"錯誤訊息": "課號和課名為必填"}, status=400)
    if not _validate_credits(credits):
        return JsonResponse({"錯誤訊息": "學分數必須介於 0.5 至 5.0 之間"}, status=400)
    if not capacity or not isinstance(capacity, int) or capacity < 1:
        return JsonResponse({"錯誤訊息": "人數上限必須為正整數"}, status=400)
    if course_type not in ("required", "elective"):
        return JsonResponse({"錯誤訊息": "必選修型別無效"}, status=400)
    if not isinstance(min_open, int) or min_open < 0:
        return JsonResponse({"錯誤訊息": "最低開課人數必須為非負整數"}, status=400)

    if Course.objects.filter(course_code=course_code).exists():
        return JsonResponse({"錯誤訊息": "課號已存在"}, status=400)

    teacher = None
    if teacher_id:
        teacher = User.objects.filter(id=teacher_id).first()
        if not teacher:
            return JsonResponse({"錯誤訊息": "指派物件不存在"}, status=400)
        try:
            if teacher.profile.role != "teacher":
                return JsonResponse({"錯誤訊息": "指派物件必須為老師角色"}, status=400)
        except UserProfile.DoesNotExist:
            return JsonResponse({"錯誤訊息": "指派物件必須為老師角色"}, status=400)

    course = Course.objects.create(
        course_code=course_code, name=name, credits=float(credits),
        capacity=capacity, teacher=teacher, is_open=is_open,
        course_type=course_type, group_name=group_name, location=location,
        min_open=min_open, syllabus=syllabus,
    )

    seen = set()
    for s in schedules:
        wd = s.get("weekday")
        per = s.get("period")
        if wd and per and (wd, per) not in seen:
            CourseSchedule.objects.create(course=course, weekday=wd, period=per)
            seen.add((wd, per))

    return JsonResponse({"message": f"課程建立成功：{course.name}"})


@role_required("admin")
def api_course_update(request, course_id):
    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    data = _parse_body(request)
    if data is None:
        return JsonResponse({"錯誤訊息": "無效的請求內容"}, status=400)

    try:
        course = Course.objects.get(id=course_id)
    except Course.DoesNotExist:
        return JsonResponse({"錯誤訊息": "課程不存在"}, status=404)

    name = data.get("name", "").strip()
    credits = data.get("credits")
    capacity = data.get("capacity")
    teacher_id = data.get("teacher_id")
    is_open = data.get("is_open", True)
    course_type = data.get("course_type")
    group_name = data.get("group_name")
    location = data.get("location")
    min_open = data.get("min_open")
    schedules = data.get("schedules", [])

    if name:
        course.name = name
    if credits is not None:
        if not _validate_credits(credits):
            return JsonResponse({"錯誤訊息": "學分數必須介於 0.5 至 5.0 之間"}, status=400)
        course.credits = float(credits)
    if capacity is not None:
        if not isinstance(capacity, int) or capacity < 1:
            return JsonResponse({"錯誤訊息": "人數上限必須為正整數"}, status=400)
        current = course.enrollments.count()
        if capacity < current:
            return JsonResponse({"錯誤訊息": f"人數上限不得低於現有選課人數（{current} 人）"}, status=400)
        course.capacity = capacity
    if course_type in ("required", "elective"):
        course.course_type = course_type
    if group_name is not None:
        course.group_name = str(group_name).strip()
    if location is not None:
        course.location = str(location).strip()
    if min_open is not None:
        if not isinstance(min_open, int) or min_open < 0:
            return JsonResponse({"錯誤訊息": "最低開課人數必須為非負整數"}, status=400)
        course.min_open = min_open
    if teacher_id is not None:
        if teacher_id:
            teacher = User.objects.filter(id=teacher_id).first()
            if not teacher:
                return JsonResponse({"錯誤訊息": "指派物件不存在"}, status=400)
            try:
                if teacher.profile.role != "teacher":
                    return JsonResponse({"錯誤訊息": "指派物件必須為老師角色"}, status=400)
            except UserProfile.DoesNotExist:
                return JsonResponse({"錯誤訊息": "指派物件必須為老師角色"}, status=400)
            course.teacher = teacher
        else:
            course.teacher = None
    course.is_open = is_open
    course.save()

    if schedules is not None:
        course.schedules.all().delete()
        seen = set()
        for s in schedules:
            wd = s.get("weekday")
            per = s.get("period")
            if wd and per and (wd, per) not in seen:
                CourseSchedule.objects.create(course=course, weekday=wd, period=per)
                seen.add((wd, per))

    return JsonResponse({"message": "課程更新成功"})


@role_required("admin")
def api_course_delete(request, course_id):
    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    try:
        course = Course.objects.get(id=course_id)
    except Course.DoesNotExist:
        return JsonResponse({"錯誤訊息": "課程不存在"}, status=404)

    count = course.enrollments.count()
    if count > 0:
        return JsonResponse({"錯誤訊息": f"此課程已有 {count} 人選課，無法刪除，請先移除選課"}, status=400)

    course.delete()
    return JsonResponse({"message": "課程刪除成功"})


@role_required("admin")
def api_user_create(request):
    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    data = _parse_body(request)
    if data is None:
        return JsonResponse({"錯誤訊息": "無效的請求內容"}, status=400)

    username = data.get("username", "").strip()
    password = data.get("password", "")
    real_name = data.get("real_name", "").strip()
    role = data.get("role", "student")
    student_id = data.get("student_id", "").strip()
    school_class_id = data.get("school_class_id")
    program_type = data.get("program_type", "")

    if not username:
        return JsonResponse({"錯誤訊息": "請輸入帳號"}, status=400)
    if not _validate_strong_password(password):
        return JsonResponse({"錯誤訊息": "密碼至少 8 碼，需包含大寫、小寫英文字母及數字"}, status=400)
    if role not in ("student", "teacher", "admin"):
        return JsonResponse({"錯誤訊息": "無效的角色"}, status=400)
    valid_programs = {value for value, _ in UserProfile.PROGRAM_CHOICES}
    if program_type and program_type not in valid_programs:
        return JsonResponse({"錯誤訊息": "無效的修業別"}, status=400)
    if User.objects.filter(username__iexact=username).exists():
        return JsonResponse({"錯誤訊息": "此帳號已被註冊"}, status=400)

    if role == "student":
        if not student_id or len(student_id) != 8:
            return JsonResponse({"錯誤訊息": "學生身份必須輸入 8 碼學號"}, status=400)
        if UserProfile.objects.filter(student_id=student_id, role="student").exists():
            return JsonResponse({"錯誤訊息": "此學號已被註冊"}, status=400)
        if not school_class_id:
            return JsonResponse({"錯誤訊息": "學生身份必須選擇班級"}, status=400)

    user = User.objects.create_user(username=username, password=password)
    profile_kwargs = {"user": user, "role": role, "real_name": real_name}
    if role == "student":
        profile_kwargs["student_id"] = student_id
        profile_kwargs["program_type"] = program_type
        from login.models import SchoolClass
        sc = SchoolClass.objects.filter(id=school_class_id).first()
        if sc:
            profile_kwargs["school_class"] = sc
    UserProfile.objects.create(**profile_kwargs)

    return JsonResponse({"message": f"帳號建立成功：{username}"})


@role_required("admin")
def api_user_role(request, user_id):
    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    data = _parse_body(request)
    if data is None:
        return JsonResponse({"錯誤訊息": "無效的請求內容"}, status=400)

    new_role = data.get("role")
    if new_role not in ("student", "teacher", "admin"):
        return JsonResponse({"錯誤訊息": "無效的角色"}, status=400)
    if int(user_id) == request.user.id:
        return JsonResponse({"錯誤訊息": "不能修改自己的角色"}, status=400)

    try:
        profile = UserProfile.objects.get(user_id=user_id)
    except UserProfile.DoesNotExist:
        return JsonResponse({"錯誤訊息": "使用者不存在"}, status=404)

    profile.role = new_role
    profile.save()
    return JsonResponse({"message": "角色修改成功"})


@role_required("admin")
def api_user_reset_password(request, user_id):
    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    data = _parse_body(request)
    if data is None:
        return JsonResponse({"錯誤訊息": "無效的請求內容"}, status=400)

    password = data.get("password", "")
    if not _validate_strong_password(password):
        return JsonResponse({
            "錯誤訊息": "密碼需為 8–50 字元，並包含大寫、小寫英文字母及數字"
        }, status=400)

    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return JsonResponse({"錯誤訊息": "使用者不存在"}, status=404)

    user.set_password(password)
    user.save()
    return JsonResponse({"message": f"已重設帳號 {user.username} 的密碼"})


@role_required("admin")
def api_user_delete(request, user_id):
    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    if int(user_id) == request.user.id:
        return JsonResponse({"錯誤訊息": "不能刪除自己的帳號"}, status=400)

    try:
        user = User.objects.get(id=user_id)
    except User.DoesNotExist:
        return JsonResponse({"錯誤訊息": "使用者不存在"}, status=404)

    if user.is_superuser:
        return JsonResponse({"錯誤訊息": "不能刪除超級管理員"}, status=400)

    profile = getattr(user, "profile", None)
    if profile and profile.role == "admin":
        if UserProfile.objects.filter(role="admin").count() <= 1:
            return JsonResponse({"錯誤訊息": "不能刪除最後一個管理員"}, status=400)

    username = user.username
    user.delete()
    return JsonResponse({"message": f"已刪除帳號 {username}"})


@role_required("admin")
def api_enrollment_list(request):
    q = request.GET.get("q", "").strip()

    enrollments = Enrollment.objects.select_related("student", "course").all()

    if q:
        enrollments = enrollments.filter(
            Q(student__username__icontains=q) |
            Q(student__profile__real_name__icontains=q) |
            Q(course__name__icontains=q)
        )

    result = []
    for e in enrollments:
        profile = getattr(e.student, "profile", None)
        result.append({
            "enrollment_id": e.id,
            "student_username": e.student.username,
            "student_name": profile.real_name if profile else e.student.username,
            "class_name": profile.school_class.name if profile and profile.school_class else "",
            "course_name": e.course.name,
            "created_at": e.created_at.strftime("%Y-%m-%d %H:%M"),
            "note": e.note,
            "status": e.status,
        })

    return JsonResponse({"enrollments": result})


@role_required("admin")
def api_withdrawal_list(request):
    status = request.GET.get("status", "")
    qs = WithdrawalRequest.objects.select_related(
        "enrollment__course", "enrollment__student"
    ).all()
    if status in ("pending", "approved", "rejected"):
        qs = qs.filter(status=status)

    result = []
    for r in qs.order_by("-requested_at")[:100]:
        e = r.enrollment
        profile = getattr(e.student, "profile", None)
        result.append({
            "id": r.id,
            "course_name": e.course.name,
            "student_name": profile.real_name if profile else e.student.username,
            "class_name": profile.school_class.name if profile and profile.school_class else "",
            "credits": e.course.credits,
            "reason": r.reason,
            "requested_at": r.requested_at.strftime("%Y-%m-%d %H:%M"),
            "status": r.status,
            "reviewed_at": r.reviewed_at.strftime("%Y-%m-%d %H:%M") if r.reviewed_at else None,
        })

    return JsonResponse({"requests": result})


@role_required("admin")
def api_withdrawal_review(request, request_id):
    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    data = _parse_body(request)
    if data is None:
        return JsonResponse({"錯誤訊息": "無效的請求內容"}, status=400)

    action = data.get("action")
    if action not in ("approve", "reject"):
        return JsonResponse({"錯誤訊息": "無效的審核動作"}, status=400)

    try:
        wd = WithdrawalRequest.objects.select_related(
            "enrollment__course"
        ).get(id=request_id)
    except WithdrawalRequest.DoesNotExist:
        return JsonResponse({"錯誤訊息": "退選申請不存在"}, status=404)

    if wd.status != "pending":
        return JsonResponse({"錯誤訊息": "這筆申請已審核過"}, status=409)

    if action == "approve":
        wd.enrollment.status = "withdrawn"
        wd.enrollment.save()
        wd.status = "approved"
        message = f"已核准退選：{wd.enrollment.course.name}"
    else:
        wd.status = "rejected"
        message = f"已駁回退選申請：{wd.enrollment.course.name}"

    wd.reviewed_by = request.user
    wd.reviewed_at = timezone.now()
    wd.save()

    return JsonResponse({"message": message})


@role_required("admin")
def api_force_add(request):
    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    data = _parse_body(request)
    if data is None:
        return JsonResponse({"錯誤訊息": "無效的請求內容"}, status=400)

    username = (data.get("username") or "").strip()
    class_id = data.get("class_id")
    course_id = data.get("course_id")

    if not course_id or (not username and not class_id):
        return JsonResponse({"錯誤訊息": "缺少必要引數"}, status=400)

    with transaction.atomic():
        try:
            course = Course.objects.select_for_update().get(id=course_id)
        except Course.DoesNotExist:
            return JsonResponse({"錯誤訊息": "課程不存在"}, status=404)

        if class_id:
            from login.models import SchoolClass
            try:
                school_class = SchoolClass.objects.get(id=class_id)
            except (SchoolClass.DoesNotExist, ValueError, TypeError):
                return JsonResponse({"錯誤訊息": "班級不存在"}, status=404)
            students = User.objects.filter(
                profile__role="student", profile__school_class=school_class
            ).select_related("profile")
            created = 0
            skipped = 0
            for student in students:
                if enrollment_error(student, course):
                    skipped += 1
                    continue
                Enrollment.objects.update_or_create(
                    student=student,
                    course=course,
                    defaults={"status": "enrolled"},
                )
                created += 1
            return JsonResponse({
                "message": f"已為班級 {school_class.name} 強制加選：新增 {created} 筆，略過 {skipped} 筆未通過檢查的選課",
                "created": created,
                "skipped": skipped,
            })

        try:
            student = User.objects.get(username=username)
        except User.DoesNotExist:
            return JsonResponse({"錯誤訊息": "學生不存在"}, status=404)

        profile = getattr(student, "profile", None)
        if not profile or profile.role != "student":
            return JsonResponse({"錯誤訊息": "指派物件必須為學生"}, status=400)

        error = enrollment_error(student, course)
        if error:
            message, status = error
            return JsonResponse({"錯誤訊息": message}, status=status)

        Enrollment.objects.update_or_create(
            student=student,
            course=course,
            defaults={"status": "enrolled"},
        )
        return JsonResponse({"message": f"已強制加選：{course.name}"})


@role_required("admin")
def api_force_drop(request):
    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    data = _parse_body(request)
    if data is None:
        return JsonResponse({"錯誤訊息": "無效的請求內容"}, status=400)

    enrollment_id = data.get("enrollment_id")
    if not enrollment_id:
        return JsonResponse({"錯誤訊息": "缺少 enrollment_id"}, status=400)

    try:
        enrollment = Enrollment.objects.get(id=enrollment_id)
    except Enrollment.DoesNotExist:
        return JsonResponse({"錯誤訊息": "選課記錄不存在"}, status=404)

    enrollment.delete()
    return JsonResponse({"message": "已強制退選"})