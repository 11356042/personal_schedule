from django.contrib import admin

from .models import (
    Announcement, Attendance, CommunityPost, Course, CourseSchedule,
    Enrollment, Semester, WithdrawalRequest,
)


class CourseScheduleInline(admin.TabularInline):
    model = CourseSchedule
    extra = 0


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ("course_code", "name", "credits", "course_type", "teacher",
                    "capacity", "min_open", "is_open")
    list_filter = ("course_type", "is_open")
    search_fields = ("course_code", "name")
    inlines = [CourseScheduleInline]


@admin.register(Enrollment)
class EnrollmentAdmin(admin.ModelAdmin):
    list_display = ("student", "course", "created_at", "grade")
    search_fields = ("student__username", "course__course_code")


@admin.register(Attendance)
class AttendanceAdmin(admin.ModelAdmin):
    list_display = ("enrollment", "date", "status", "recorded_by")
    list_filter = ("status",)


@admin.register(CommunityPost)
class CommunityPostAdmin(admin.ModelAdmin):
    list_display = ("student", "course", "content", "created_at")


@admin.register(Semester)
class SemesterAdmin(admin.ModelAdmin):
    list_display = ("academic_year", "term", "enrollment_open", "is_current", "start_date", "end_date")
    list_filter = ("enrollment_open", "is_current")


@admin.register(WithdrawalRequest)
class WithdrawalRequestAdmin(admin.ModelAdmin):
    list_display = ("enrollment", "status", "requested_at", "reviewed_by", "reviewed_at")
    list_filter = ("status",)


@admin.register(Announcement)
class AnnouncementAdmin(admin.ModelAdmin):
    list_display = ("title", "audience", "author", "created_at")
    list_filter = ("audience",)