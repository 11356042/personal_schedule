from django.utils import timezone

ENROLL_CREDIT_MIN = 1.0
ENROLL_CREDIT_MAX = 25.0
WITHDRAWAL_MIN_CREDITS = 15.0

WEEKDAY_LABELS = {
    1: "星期一", 2: "星期二", 3: "星期三", 4: "星期四",
    5: "星期五", 6: "星期六", 7: "星期日",
}

ALL_PERIODS = list(range(1, 15))


def get_today_weekday():
    wd = timezone.localtime().isoweekday()
    if wd > 5:
        return None
    return wd


def teacher_name_of(course):
    if not course.teacher:
        return ""
    try:
        return course.teacher.profile.real_name or course.teacher.username
    except Exception:
        return course.teacher.username


def format_schedule(schedules):
    """將時段清單格式化為「星期一 第1,2,3節、星期三 第5節」。"""
    by_day = {}
    for s in schedules:
        by_day.setdefault(s.weekday, []).append(s.period)
    parts = []
    for wd in sorted(by_day):
        periods = sorted(by_day[wd])
        label = WEEKDAY_LABELS.get(wd, f"星期{wd}")
        parts.append(f"{label} 第{','.join(str(p) for p in periods)}節")
    return "、".join(parts)


def build_week_grid(courses):
    grid = {}
    for course in courses:
        info = {
            "course_name": course.name,
            "teacher": teacher_name_of(course),
            "location": course.location,
            "course_type": course.course_type,
        }
        for s in course.schedules.all():
            grid[(s.weekday, s.period)] = info
    return grid