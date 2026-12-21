from courses.models import Semester


def campusflow(request):
    semester = Semester.objects.filter(is_current=True).first()
    return {
        "cf_semester": semester,
        "cf_enrollment_open": bool(semester and semester.enrollment_open),
    }