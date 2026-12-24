from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from courses.models import Course, Semester
from courses.utils import teacher_name_of
from login.models import SchoolClass


PERIOD_TIMES = {
    1: "08:10～09:00",
    2: "09:10～10:00",
    3: "10:10～11:00",
    4: "11:10～12:00",
    5: "13:30～14:20",
    6: "14:25～15:15",
    7: "15:25～16:15",
    8: "16:20～17:10",
}

WEEKDAYS = [
    (1, "星期一"),
    (2, "星期二"),
    (3, "星期三"),
    (4, "星期四"),
    (5, "星期五"),
]


def _home_url(user):
    try:
        role = user.profile.role
    except Exception:
        role = "student"
    if role == "admin":
        return "/admin-panel/"
    if role == "teacher":
        return "/teacher/timetable/"
    if role == "student":
        return "/student/dashboard/"
    return "/dashboard/"


@login_required
def home(request):
    return redirect(_home_url(request.user))


@login_required
def schedule(request):
    semesters = list(Semester.objects.all())
    years = sorted({s.academic_year for s in semesters}, reverse=True)
    semester_terms = [str(term) for term, _ in Semester.TERM_CHOICES]
    classes = list(SchoolClass.objects.select_related("department").order_by("name"))
    class_names = [c.name for c in classes]

    year = request.GET.get("year", years[0] if years else "")
    semester = request.GET.get(
        "semester", semester_terms[0] if semester_terms else ""
    )
    class_name = request.GET.get(
        "class_name", class_names[0] if class_names else ""
    )

    if year not in years:
        year = years[0] if years else ""
    if semester not in semester_terms:
        semester = semester_terms[0] if semester_terms else ""
    if class_name not in class_names:
        class_name = class_names[0] if class_names else ""

    semester_obj = Semester.objects.filter(
        academic_year=year, term=semester
    ).first()
    school_class = SchoolClass.objects.filter(
        name=class_name
    ).select_related("department").first()

    courses = []
    if semester_obj and school_class and school_class.department and school_class.grade:
        grade_token = str(school_class.grade)
        candidates = Course.objects.filter(
            semester=semester_obj,
            department=school_class.department,
            is_open=True,
        ).prefetch_related("schedules", "teacher__profile")
        for course in candidates:
            levels = [
                g.strip()
                for g in (course.grade_levels or "").split(",")
                if g.strip()
            ]
            if grade_token in levels and course.is_open_success:
                courses.append(course)

    grid = {}
    for course in courses:
        for schedule_item in course.schedules.all():
            if 1 <= schedule_item.weekday <= 5 and 1 <= schedule_item.period <= 8:
                grid[(schedule_item.weekday, schedule_item.period)] = {
                    "course_name": course.name,
                    "teacher": teacher_name_of(course),
                    "classroom": course.location,
                }

    rows = []
    for period in range(1, 9):
        cells = []
        for weekday in range(1, 6):
            cells.append(grid.get((weekday, period), {
                "course_name": "",
                "teacher": "",
                "classroom": "",
            }))
        rows.append({
            "period": period,
            "time": PERIOD_TIMES[period],
            "cells": cells,
        })

    return render(request, "timetable.html", {
        "year": year,
        "semester": semester,
        "class_name": class_name,
        "years": years,
        "semesters": semester_terms,
        "classes": class_names,
        "weekdays": WEEKDAYS,
        "rows": rows,
        "username": request.user.username,
    })


@login_required
def logout_view(request):
    if request.method == "POST":
        logout(request)
    return redirect("/login/")
