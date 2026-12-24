from django.urls import path

from . import views_student

urlpatterns = [
    path("dashboard/", views_student.student_dashboard, name="student_dashboard"),
    path("courses/", views_student.course_hall, name="student_courses"),
    path("withdrawal/", views_student.withdrawal_page, name="student_withdrawal"),
    path("api/withdrawal/request/", views_student.api_withdrawal_request, name="api_withdrawal_request"),
    path("api/withdrawal/cancel/", views_student.api_withdrawal_cancel, name="api_withdrawal_cancel"),
    path("my-timetable/", views_student.my_timetable, name="student_my_timetable"),
    path("enrolled/", views_student.enrolled_list, name="student_enrolled"),
    path("teacher-timetable/", views_student.teacher_timetable, name="student_teacher_timetable"),
]