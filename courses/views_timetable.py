from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.http import JsonResponse
from django.shortcuts import render

from login.models import Department, OfficeHour, SchoolClass, UserProfile

from .models import Course, Semester
from .utils import teacher_name_of


@login_required
def api_timetable(request):
    courses = Course.objects.filter(is_open=True).prefetch_related("schedules")
    opened = [c for c in courses if c.is_open_success]

    grid = build_grid_from_courses(opened)

    result = []
    for weekday in range(1, 6):
        for period in range(1, 9):
            key = (weekday, period)
            if key in grid:
                result.append({"weekday": weekday, "period": period, **grid[key]})

    return JsonResponse({
        "schedule": result,
        "total_courses": len(opened),
    })


def build_grid_from_courses(courses):
    grid = {}
    for course in courses:
        for s in course.schedules.all():
            grid[(s.weekday, s.period)] = {
                "course_id": course.id,
                "course_name": course.name,
                "teacher": teacher_name_of(course),
                "location": course.location,
                "course_type": course.course_type,
            }
    return grid


def _semester_queryset():
    return Semester.objects.all()


@login_required
def class_schedule_page(request):
    return render(request, "class_schedule.html", {})


@login_required
def api_class_schedule_options(request):
    semesters = [
        {
            "id": s.id,
            "label": s.label,
            "is_current": s.is_current,
            "academic_year": s.academic_year,
            "term": s.term,
        }
        for s in _semester_queryset()
    ]
    departments = [
        {"id": d.id, "name": d.name}
        for d in Department.objects.order_by("code")
    ]
    classes = []
    for c in SchoolClass.objects.select_related("department").order_by("name"):
        class_program_types = list(
            UserProfile.objects.filter(school_class=c)
            .exclude(program_type="")
            .values_list("program_type", flat=True)
            .distinct()
        )
        classes.append({
            "id": c.id,
            "name": c.name,
            "department_id": c.department_id,
            "grade": c.grade,
            "program_types": class_program_types,
        })
    program_types = list(
        UserProfile.objects.exclude(program_type="")
        .values_list("program_type", flat=True)
        .distinct()
    )
    return JsonResponse({
        "semesters": semesters,
        "departments": departments,
        "classes": classes,
        "program_types": program_types,
    })


@login_required
def api_class_schedule(request):
    semester_id = request.GET.get("semester_id")
    class_id = request.GET.get("class_id")

    semester = None
    if semester_id:
        semester = Semester.objects.filter(id=semester_id).first()
    if semester is None:
        semester = Semester.objects.filter(is_current=True).first()

    school_class = SchoolClass.objects.filter(id=class_id).first() if class_id else None
    if school_class is None:
        school_class = SchoolClass.objects.select_related("department").first()

    courses = []
    if semester and school_class and school_class.department and school_class.grade:
        grade_token = str(school_class.grade)
        candidates = Course.objects.filter(
            semester=semester,
            department=school_class.department,
            is_open=True,
        ).prefetch_related("schedules")
        for c in candidates:
            levels = [g.strip() for g in (c.grade_levels or "").split(",") if g.strip()]
            if grade_token in levels and c.is_open_success:
                courses.append(c)

    cells = []
    course_options = []
    for course in courses:
        schedules = [
            {"weekday": s.weekday, "period": s.period}
            for s in course.schedules.all()
            if 1 <= s.weekday <= 5 and 1 <= s.period <= 8
        ]
        course_options.append({
            "id": course.id,
            "name": course.name,
            "credits": str(course.credits),
            "course_type": course.course_type,
            "teacher": teacher_name_of(course),
            "location": course.location,
            "schedules": schedules,
        })
        for s in course.schedules.all():
            if 1 <= s.weekday <= 5 and 1 <= s.period <= 8:
                cells.append({
                    "course_id": course.id,
                    "weekday": s.weekday,
                    "period": s.period,
                    "course_name": course.name,
                    "teacher": teacher_name_of(course),
                    "location": course.location,
                    "course_type": course.course_type,
                })

    return JsonResponse({
        "semester": semester.label if semester else None,
        "class_name": school_class.name if school_class else None,
        "cells": cells,
        "course_options": course_options,
        "total_courses": len(courses),
    })


@login_required
def teacher_schedule_page(request):
    return render(request, "teacher_schedule.html", {})


@login_required
def api_teacher_schedule_options(request):
    semesters = [
        {
            "id": s.id,
            "label": s.label,
            "is_current": s.is_current,
            "academic_year": s.academic_year,
            "term": s.term,
        }
        for s in _semester_queryset()
    ]
    departments = [
        {"id": d.id, "name": d.name}
        for d in Department.objects.order_by("code")
    ]
    teachers = []
    for profile in UserProfile.objects.filter(role="teacher").select_related("user", "department"):
        teachers.append({
            "id": profile.user_id,
            "name": profile.real_name or profile.user.username,
            "department_id": profile.department_id,
            "office_location": profile.office_location,
            "office_phone": profile.office_phone,
            "office_hours": profile.office_hours,
        })
    return JsonResponse({"semesters": semesters, "departments": departments, "teachers": teachers})


@login_required
def api_teacher_schedule(request):
    semester_id = request.GET.get("semester_id")
    teacher_id = request.GET.get("teacher_id")
    department_id = request.GET.get("department_id")

    semester = None
    if semester_id:
        semester = Semester.objects.filter(id=semester_id).first()
    if semester is None:
        semester = Semester.objects.filter(is_current=True).first()

    teacher = User.objects.filter(id=teacher_id).first() if teacher_id else None
    if teacher is None:
        teacher = UserProfile.objects.filter(role="teacher").select_related("user").first()
        teacher = teacher.user if teacher else None

    profile = None
    if teacher:
        try:
            profile = teacher.profile
        except UserProfile.DoesNotExist:
            profile = None

    cells = []
    total_courses = 0
    if teacher and semester:
        courses = Course.objects.filter(
            teacher=teacher, semester=semester, is_open=True,
        ).prefetch_related("schedules")
        if department_id:
            courses = courses.filter(teacher__profile__department_id=department_id)
        opened = [c for c in courses if c.is_open_success]
        total_courses = len(opened)
        for course in opened:
            for s in course.schedules.all():
                if 1 <= s.weekday <= 5 and 1 <= s.period <= 8:
                    cells.append({
                        "course_id": course.id,
                        "weekday": s.weekday,
                        "period": s.period,
                        "course_name": course.name,
                        "teacher": teacher_name_of(course),
                        "location": course.location,
                        "course_type": course.course_type,
                    })
        for oh in OfficeHour.objects.filter(teacher=teacher):
            if 1 <= oh.weekday <= 5 and 1 <= oh.period <= 8:
                cells.append({
                    "weekday": oh.weekday,
                    "period": oh.period,
                    "course_name": "Office Hour",
                    "teacher": profile.real_name if profile else "",
                    "location": "",
                    "course_type": "office",
                })

    return JsonResponse({
        "semester": semester.label if semester else None,
        "teacher_name": (profile.real_name if profile else "") or (teacher.username if teacher else None),
        "office_location": profile.office_location if profile else "",
        "office_phone": profile.office_phone if profile else "",
        "office_hours": profile.office_hours if profile else "",
        "cells": cells,
        "total_courses": total_courses,
    })