from datetime import date, datetime

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone

from courses.models import (
    Course,
    CourseSchedule,
    Enrollment,
    Semester,
)
from login.models import Department, SchoolClass, UserProfile


class Command(BaseCommand):
    help = "建立示範帳號、學期與課程（可重複執行）"

    def _get_or_create_user(self, username, password, *, is_staff=False, is_superuser=False):
        user, created = User.objects.get_or_create(username=username)
        if created:
            user.set_password(password)
            user.is_staff = is_staff
            user.is_superuser = is_superuser
            user.save()
        return user

    def handle(self, *args, **options):
        department, _ = Department.objects.get_or_create(
            code="IM", defaults={"name": "資訊管理系"}
        )

        school_class, _ = SchoolClass.objects.get_or_create(
            name="資管一甲",
            defaults={"department": department, "grade": 1},
        )

        semester, _ = Semester.objects.update_or_create(
            academic_year="115",
            term=1,
            defaults={
                "start_date": date(2026, 9, 1),
                "end_date": date(2027, 1, 31),
                "enrollment_open": True,
                "enrollment_start": timezone.make_aware(datetime(2026, 12, 15, 9, 0)),
                "enrollment_end": timezone.make_aware(datetime(2027, 1, 15, 17, 0)),
                "withdrawal_deadline": date(2026, 12, 31),
                "is_current": True,
            },
        )
        Semester.objects.filter(is_current=True).exclude(pk=semester.pk).update(
            is_current=False
        )

        admin_user = self._get_or_create_user(
            "admin", "Admin123!", is_staff=True, is_superuser=True
        )
        UserProfile.objects.get_or_create(
            user=admin_user,
            defaults={"role": "admin", "real_name": "系統管理員"},
        )

        teacher_user = self._get_or_create_user("teacher01", "Teacher123!")
        UserProfile.objects.get_or_create(
            user=teacher_user,
            defaults={
                "role": "teacher",
                "real_name": "陳老師",
                "department": department,
                "office_location": "資館 501",
                "office_phone": "2101",
                "office_hours": "週三 12:00–13:00",
            },
        )

        student_user = self._get_or_create_user("11356042", "Student123!")
        UserProfile.objects.get_or_create(
            user=student_user,
            defaults={
                "role": "student",
                "real_name": "測試學生",
                "student_id": "11356042",
                "school_class": school_class,
                "department": department,
                "grade": 1,
                "advisor_name": "陳老師",
                "enrollment_year": 115,
                "program_type": "四技",
            },
        )

        courses_data = [
            {
                "code": "IM101",
                "name": "商業智慧導論",
                "credits": 3,
                "capacity": 40,
                "course_type": "required",
                "location": "資館 R101",
                "grade_levels": "1,2",
                "syllabus": "介紹商業智慧的基本概念、資料分析流程與決策應用。",
                "schedules": [(1, 1), (1, 2)],
            },
            {
                "code": "IM102",
                "name": "資料庫系統",
                "credits": 3,
                "capacity": 40,
                "course_type": "required",
                "location": "資館 R102",
                "grade_levels": "1,2,3",
                "syllabus": "介紹關聯式資料庫設計、SQL 查詢、正規化與交易管理。",
                "schedules": [(3, 3), (3, 4)],
            },
            {
                "code": "IM201",
                "name": "顧客關係管理",
                "credits": 2,
                "capacity": 30,
                "course_type": "elective",
                "location": "資館 R201",
                "grade_levels": "2,3,4",
                "syllabus": "探討顧客價值分析、忠誠度經營與關係行銷策略。",
                "schedules": [(2, 1), (2, 2)],
            },
            {
                "code": "IM202",
                "name": "行銷分析",
                "credits": 2,
                "capacity": 30,
                "course_type": "elective",
                "location": "資館 R202",
                "grade_levels": "2,3,4",
                "syllabus": "運用統計與資料分析方法，評估行銷活動成效。",
                "schedules": [(4, 5), (4, 6)],
            },
        ]

        created_courses = []
        for data in courses_data:
            course, created = Course.objects.update_or_create(
                course_code=data["code"],
                defaults={
                    "name": data["name"],
                    "credits": data["credits"],
                    "capacity": data["capacity"],
                    "teacher": teacher_user,
                    "is_open": True,
                    "course_type": data["course_type"],
                    "group_name": "",
                    "location": data["location"],
                    "min_open": 1,
                    "syllabus": data["syllabus"],
                    "semester": semester,
                    "department": department,
                    "grade_levels": data["grade_levels"],
                },
            )
            for weekday, period in data["schedules"]:
                CourseSchedule.objects.get_or_create(
                    course=course, weekday=weekday, period=period
                )
            created_courses.append(course)

        for course in created_courses[:2]:
            Enrollment.objects.get_or_create(student=student_user, course=course)

        self.stdout.write(self.style.SUCCESS("示範資料建立完成"))
        self.stdout.write(f"  學期：{semester.label}（選課{'開放' if semester.enrollment_open else '鎖定'}）")
        self.stdout.write("  管理員：admin / Admin123!")
        self.stdout.write("  學生：11356042 / Student123!")
        self.stdout.write("  老師：teacher01 / Teacher123!")
        self.stdout.write(f"  課程：{Course.objects.count()} 門")
        self.stdout.write(f"  選課：{Enrollment.objects.count()} 筆")
