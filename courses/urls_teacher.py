from django.urls import path

from . import views_teacher

urlpatterns = [
    path("courses/", views_teacher.teacher_courses, name="teacher_courses"),
    path("courses/<int:course_id>/roster/", views_teacher.teacher_roster, name="teacher_roster"),
    path("timetable/", views_teacher.teacher_timetable, name="teacher_timetable"),
    path("attendance/", views_teacher.teacher_attendance, name="teacher_attendance"),
]