from django.urls import path

from . import views_admin

urlpatterns = [
    path("", views_admin.admin_panel, name="admin_panel"),
    path("courses/", views_admin.admin_courses, name="admin_courses"),
    path("enrollments/", views_admin.admin_enrollments, name="admin_enrollments"),
]