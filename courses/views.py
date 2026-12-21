from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.shortcuts import redirect, render

from .models import Enrollment
from .utils import get_today_weekday


@login_required
def dashboard(request):
    user = request.user
    try:
        role = user.profile.role
    except Exception:
        role = "student"

    if role == "admin":
        return redirect("/admin-panel/")

    weekday = get_today_weekday()
    today_schedule = []

    if weekday is not None:
        if role == "teacher":
            courses = user.teaching_courses.annotate(
                num_enrolled=Count("enrollments")
            )
            entries = []
            for course in courses:
                for s in course.schedules.filter(weekday=weekday):
                    entries.append({
                        "period": s.period,
                        "course_name": course.name,
                        "enrolled_count": course.num_enrolled,
                    })
            entries.sort(key=lambda x: x["period"])
            today_schedule = entries
        else:
            enrollments = Enrollment.objects.filter(
                student=user,
                course__schedules__weekday=weekday,
            ).select_related("course").distinct()
            for e in enrollments:
                for s in e.course.schedules.filter(weekday=weekday):
                    today_schedule.append({
                        "period": s.period,
                        "course_name": e.course.name,
                    })
            today_schedule.sort(key=lambda x: x["period"])

    return render(request, "dashboard.html", {
        "today_schedule": today_schedule,
        "role": role,
    })