from django.utils import timezone

from .models import Enrollment

ENROLL_CREDIT_MIN = 1.0
ENROLL_CREDIT_MAX = 25.0
WITHDRAWAL_MIN_CREDITS = 9.0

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
            if 1 <= s.weekday <= 5 and 1 <= s.period <= 8:
                grid[(s.weekday, s.period)] = info
    return grid


def enrollment_error(student, course):
    if not course.is_open:
        return "此課程未開放選課", 400

    if Enrollment.objects.filter(
        student=student, course=course, status="enrolled"
    ).exists():
        return "您已加選過這門課", 409

    if course.enrolled_count >= course.capacity:
        return "這門課已額滿，無法加選", 409

    my_enrollments = (
        Enrollment.objects.filter(student=student, status="enrolled")
        .select_related("course")
        .prefetch_related("course__schedules")
    )
    my_total = sum(e.course.credits for e in my_enrollments)
    if my_total + course.credits > ENROLL_CREDIT_MAX:
        return (
            f"加選後總學分將超過上限 {ENROLL_CREDIT_MAX:g} 學分（目前 {my_total:g} ＋ 本課程 {course.credits:g}）",
            400,
        )

    my_slots = {
        (s.weekday, s.period)
        for e in my_enrollments
        for s in e.course.schedules.all()
    }
    for s in course.schedules.all():
        if (s.weekday, s.period) in my_slots:
            conflict = Enrollment.objects.filter(
                student=student,
                status="enrolled",
                course__schedules__weekday=s.weekday,
                course__schedules__period=s.period,
            ).select_related("course").first()
            conflict_name = conflict.course.name if conflict else "其他課程"
            return (
                f"時段衝堂：與「{conflict_name}」（{format_schedule([s])}）衝突",
                409,
            )

    return None