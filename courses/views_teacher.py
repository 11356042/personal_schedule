import json

from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Count, Q
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone

from login.decorators import role_required

from .models import Attendance, Course, Enrollment
from .utils import build_week_grid, format_schedule, teacher_name_of


@role_required("teacher")
def teacher_timetable(request):
    courses = Course.objects.filter(
        teacher=request.user, is_open=True
    ).annotate(
        _cnt=Count("enrollments", filter=Q(enrollments__status="enrolled"))
    ).prefetch_related("schedules")
    opened = [c for c in courses if c.is_open_success]
    weekly = build_week_grid(opened)

    course_list = []
    for c in opened:
        course_list.append({
            "id": c.id,
            "name": c.name,
            "credits": c.credits,
            "schedule_str": format_schedule(c.schedules.all()),
            "location": c.location,
            "enrolled_count": c._cnt,
            "capacity": c.capacity,
        })

    return render(request, "teacher_timetable.html", {
        "weekly_json": json.dumps({f"{k[0]}-{k[1]}": v for k, v in weekly.items()}, ensure_ascii=False),
        "course_count": len(opened),
        "course_list": course_list,
    })


@role_required("teacher")
def teacher_courses(request):
    courses = Course.objects.filter(
        teacher=request.user
    ).annotate(
        num_enrolled=Count("enrollments", filter=Q(enrollments__status="enrolled"))
    ).prefetch_related("schedules")

    course_list = []
    for c in courses:
        schedule_str = format_schedule(c.schedules.all())
        course_list.append({
            "id": c.id,
            "name": c.name,
            "credits": c.credits,
            "schedule_str": schedule_str,
            "location": c.location,
            "enrolled_count": c.num_enrolled,
            "capacity": c.capacity,
            "is_open_success": c.is_open_success,
            "min_open": c.min_open,
            "syllabus": c.syllabus,
        })

    return render(request, "teacher_courses.html", {"course_list": course_list})


@role_required("teacher")
def teacher_roster(request, course_id):
    try:
        course = Course.objects.get(id=course_id, teacher=request.user)
    except Course.DoesNotExist:
        return redirect("/dashboard/")

    enrollments = Enrollment.objects.filter(
        course=course, status="enrolled"
    ).select_related("student")
    roster = []
    for e in enrollments:
        profile = getattr(e.student, "profile", None)
        roster.append({
            "enrollment_id": e.id,
            "student_id": profile.student_id if profile else "",
            "real_name": profile.real_name if profile else e.student.username,
            "class_name": profile.school_class.name if profile and profile.school_class else "",
            "grade": e.grade,
            "note": e.note,
        })

    return render(request, "teacher_roster.html", {
        "course": course,
        "roster": roster,
    })


@login_required
def api_grade(request):
    try:
        role = request.user.profile.role
    except Exception:
        return JsonResponse({"錯誤訊息": "您沒有權限存取此功能"}, status=403)
    if role != "teacher":
        return JsonResponse({"錯誤訊息": "您沒有權限存取此功能"}, status=403)

    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    try:
        data = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"錯誤訊息": "無效的請求內容"}, status=400)

    enrollment_id = data.get("enrollment_id")
    if not enrollment_id:
        return JsonResponse({"錯誤訊息": "缺少 enrollment_id"}, status=400)

    try:
        enrollment = Enrollment.objects.select_related("course").get(id=enrollment_id)
    except Enrollment.DoesNotExist:
        return JsonResponse({"錯誤訊息": "選課紀錄不存在"}, status=404)

    if enrollment.course.teacher_id != request.user.id:
        return JsonResponse({"錯誤訊息": "您沒有權限管理此課程的成績"}, status=403)

    grade_raw = data.get("grade", "")
    if grade_raw == "" or grade_raw is None:
        enrollment.grade = None
    else:
        try:
            grade_val = int(grade_raw)
            if grade_val < 0 or grade_val > 100:
                return JsonResponse({"錯誤訊息": "成績必須是 0-100 的整數或空白"}, status=400)
            enrollment.grade = grade_val
        except (ValueError, TypeError):
            return JsonResponse({"錯誤訊息": "成績必須是 0-100 的整數或空白"}, status=400)

    note = data.get("note", "")
    if len(note) > 200:
        return JsonResponse({"錯誤訊息": "備註長度上限為 200 字"}, status=400)
    enrollment.note = note

    enrollment.save()
    return JsonResponse({"message": "成績儲存成功"})


@role_required("teacher")
def teacher_attendance(request):
    courses = Course.objects.filter(teacher=request.user).order_by("name")
    selected_id = request.GET.get("course_id", "")
    date_str = request.GET.get("date", "")

    try:
        record_date = timezone.datetime.strptime(date_str, "%Y-%m-%d").date() if date_str else timezone.localdate()
    except ValueError:
        record_date = timezone.localdate()

    roster = []
    selected_course = None
    if selected_id:
        selected_course = Course.objects.filter(id=selected_id, teacher=request.user).first()

    if selected_course:
        for e in Enrollment.objects.filter(course=selected_course).select_related("student"):
            profile = getattr(e.student, "profile", None)
            existing = Attendance.objects.filter(enrollment=e, date=record_date).first()
            roster.append({
                "enrollment_id": e.id,
                "student_id": profile.student_id if profile else "",
                "real_name": profile.real_name if profile else e.student.username,
                "class_name": profile.school_class.name if profile and profile.school_class else "",
                "status": existing.status if existing else "",
            })

    return render(request, "teacher_attendance.html", {
        "courses": courses,
        "selected_course": selected_course,
        "record_date": record_date.isoformat(),
        "roster": roster,
    })


@login_required
def api_attendance_save(request):
    try:
        role = request.user.profile.role
    except Exception:
        return JsonResponse({"錯誤訊息": "您沒有權限存取此功能"}, status=403)
    if role != "teacher":
        return JsonResponse({"錯誤訊息": "您沒有權限存取此功能"}, status=403)

    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    try:
        data = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"錯誤訊息": "無效的請求內容"}, status=400)

    course_id = data.get("course_id")
    date_str = data.get("date")
    records = data.get("records", [])

    if not course_id or not date_str or not isinstance(records, list):
        return JsonResponse({"錯誤訊息": "缺少必要引數"}, status=400)

    try:
        course = Course.objects.get(id=course_id, teacher=request.user)
    except Course.DoesNotExist:
        return JsonResponse({"錯誤訊息": "課程不存在或不屬於您"}, status=403)

    try:
        record_date = timezone.datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return JsonResponse({"錯誤訊息": "日期格式必須為 YYYY-MM-DD"}, status=400)

    valid_statuses = {s for s, _ in Attendance.STATUS_CHOICES}
    saved = 0

    with transaction.atomic():
        for rec in records:
            enrollment_id = rec.get("enrollment_id")
            status = rec.get("status", "present")
            if status not in valid_statuses:
                return JsonResponse({"錯誤訊息": "無效的出缺勤狀態"}, status=400)
            try:
                enrollment = Enrollment.objects.select_related("course").get(
                    id=enrollment_id, course=course
                )
            except Enrollment.DoesNotExist:
                continue
            Attendance.objects.update_or_create(
                enrollment=enrollment,
                date=record_date,
                defaults={"status": status, "recorded_by": request.user},
            )
            saved += 1

    return JsonResponse({"message": f"已儲存 {saved} 筆點名紀錄"})


@login_required
def api_teacher_syllabus(request):
    try:
        role = request.user.profile.role
    except Exception:
        return JsonResponse({"錯誤訊息": "您沒有權限存取此功能"}, status=403)
    if role != "teacher":
        return JsonResponse({"錯誤訊息": "您沒有權限存取此功能"}, status=403)

    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    try:
        data = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return JsonResponse({"錯誤訊息": "無效的請求內容"}, status=400)

    course_id = data.get("course_id")
    syllabus = data.get("syllabus", "")

    if course_id is None:
        return JsonResponse({"錯誤訊息": "缺少 course_id"}, status=400)

    try:
        course = Course.objects.get(id=course_id, teacher=request.user)
    except Course.DoesNotExist:
        return JsonResponse({"錯誤訊息": "課程不存在或不屬於您"}, status=403)

    if len(syllabus) > 5000:
        return JsonResponse({"錯誤訊息": "教學大綱長度上限為 5000 字"}, status=400)

    course.syllabus = syllabus
    course.save()
    return JsonResponse({"message": "教學大綱已儲存"})