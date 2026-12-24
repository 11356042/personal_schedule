from django.urls import path, include

from . import views
from . import views_student
from . import views_teacher
from . import views_admin
from . import views_timetable

urlpatterns = [
    path("dashboard/", views.dashboard, name="dashboard"),
    path("api/timetable/", views_timetable.api_timetable, name="api_timetable"),
    path("class-schedule/", views_timetable.class_schedule_page, name="class_schedule"),
    path("teacher-schedule/", views_timetable.teacher_schedule_page, name="teacher_schedule"),
    path("api/schedule/class-options/", views_timetable.api_class_schedule_options, name="api_class_schedule_options"),
    path("api/schedule/class/", views_timetable.api_class_schedule, name="api_class_schedule"),
    path("api/schedule/teacher-options/", views_timetable.api_teacher_schedule_options, name="api_teacher_schedule_options"),
    path("api/schedule/teacher/", views_timetable.api_teacher_schedule, name="api_teacher_schedule"),
    path("student/", include("courses.urls_student")),
    path("teacher/", include("courses.urls_teacher")),
    path("admin-panel/", include("courses.urls_admin")),
    # Student APIs
    path("api/student/courses/", views_student.api_course_list, name="api_student_courses"),
    path("api/student/enroll/", views_student.api_enroll, name="api_student_enroll"),
    path("api/student/drop/", views_student.api_drop, name="api_student_drop"),
    path("api/student/course/<int:course_id>/syllabus/", views_student.api_course_syllabus, name="api_student_course_syllabus"),
    # Teacher APIs
    path("api/teacher/grade/", views_teacher.api_grade, name="api_teacher_grade"),
    path("api/teacher/syllabus/", views_teacher.api_teacher_syllabus, name="api_teacher_syllabus"),
    path("api/teacher/attendance/save/", views_teacher.api_attendance_save, name="api_teacher_attendance_save"),
    # Admin APIs
    path("api/admin/semester/enrollment-toggle/", views_admin.api_semester_enrollment_toggle, name="api_admin_enrollment_toggle"),
    path("api/admin/course/create/", views_admin.api_course_create, name="api_admin_course_create"),
    path("api/admin/course/<int:course_id>/update/", views_admin.api_course_update, name="api_admin_course_update"),
    path("api/admin/course/<int:course_id>/delete/", views_admin.api_course_delete, name="api_admin_course_delete"),
    path("api/admin/user/create/", views_admin.api_user_create, name="api_admin_user_create"),
    path("api/admin/user/<int:user_id>/role/", views_admin.api_user_role, name="api_admin_user_role"),
    path("api/admin/user/<int:user_id>/reset-password/", views_admin.api_user_reset_password, name="api_admin_user_reset_password"),
    path("api/admin/user/<int:user_id>/delete/", views_admin.api_user_delete, name="api_admin_user_delete"),
    path("api/admin/enrollments/", views_admin.api_enrollment_list, name="api_admin_enrollments"),
    path("api/admin/enroll/force-add/", views_admin.api_force_add, name="api_admin_force_add"),
    path("api/admin/enroll/force-drop/", views_admin.api_force_drop, name="api_admin_force_drop"),
    path("api/admin/withdrawals/", views_admin.api_withdrawal_list, name="api_admin_withdrawals"),
    path("api/admin/withdrawal/<int:request_id>/review/", views_admin.api_withdrawal_review, name="api_admin_withdrawal_review"),
]