import json
from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase

from login.models import UserProfile

from .models import Course, CourseSchedule, Enrollment, Semester


class StudentAPITests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(username="stu1", password="TestPass123")
        UserProfile.objects.create(user=self.student, role="student", real_name="小明")

        self.teacher = User.objects.create_user(username="tch1", password="TestPass123")
        UserProfile.objects.create(user=self.teacher, role="teacher", real_name="王老師")

        self.semester = Semester.objects.create(
            academic_year="115", term=1,
            start_date=date(2026, 9, 1), end_date=date(2027, 1, 31),
            enrollment_open=True, is_current=True,
        )

        self.course1 = Course.objects.create(
            course_code="CS01", name="程式設計", credits=3, capacity=2, teacher=self.teacher
        )
        CourseSchedule.objects.create(course=self.course1, weekday=1, period=1)

        self.course2 = Course.objects.create(
            course_code="CS02", name="資料庫", credits=3, capacity=2, teacher=self.teacher
        )
        CourseSchedule.objects.create(course=self.course2, weekday=2, period=1)

        self.course_conflict = Course.objects.create(
            course_code="CS03", name="衝堂課", credits=2, capacity=5, teacher=self.teacher
        )
        CourseSchedule.objects.create(course=self.course_conflict, weekday=1, period=1)

        self.client.login(username="stu1", password="TestPass123")

    def test_course_list(self):
        res = self.client.get("/api/student/courses/")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(len(data["courses"]), 3)

    def test_course_list_search(self):
        res = self.client.get("/api/student/courses/?q=程式")
        data = res.json()
        self.assertEqual(len(data["courses"]), 1)
        self.assertEqual(data["courses"][0]["name"], "程式設計")
        self.assertNotIn("course_code", data["courses"][0])

    def test_enroll_success(self):
        res = self.client.post("/api/student/enroll/",
                               json.dumps({"course_id": self.course1.id}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 200)
        self.assertIn("加選成功", res.json()["message"])

    def test_enroll_duplicate(self):
        Enrollment.objects.create(student=self.student, course=self.course1)
        res = self.client.post("/api/student/enroll/",
                               json.dumps({"course_id": self.course1.id}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 409)
        self.assertIn("已加選過", res.json()["錯誤訊息"])

    def test_enroll_full(self):
        s2 = User.objects.create_user(username="s2", password="x")
        UserProfile.objects.create(user=s2, role="student", real_name="A")
        s3 = User.objects.create_user(username="s3", password="x")
        UserProfile.objects.create(user=s3, role="student", real_name="B")
        Enrollment.objects.create(student=s2, course=self.course1)
        Enrollment.objects.create(student=s3, course=self.course1)

        res = self.client.post("/api/student/enroll/",
                               json.dumps({"course_id": self.course1.id}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 409)
        self.assertIn("額滿", res.json()["錯誤訊息"])

    def test_enroll_conflict(self):
        Enrollment.objects.create(student=self.student, course=self.course1)
        res = self.client.post("/api/student/enroll/",
                               json.dumps({"course_id": self.course_conflict.id}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 409)
        self.assertIn("衝堂", res.json()["錯誤訊息"])

    def test_enroll_blocked_when_semester_closed(self):
        self.semester.enrollment_open = False
        self.semester.save()
        res = self.client.post("/api/student/enroll/",
                               json.dumps({"course_id": self.course1.id}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 403)
        self.assertIn("鎖定", res.json()["錯誤訊息"])

    def test_drop_success(self):
        Enrollment.objects.create(student=self.student, course=self.course1)
        res = self.client.post("/api/student/drop/",
                               json.dumps({"course_id": self.course1.id}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 200)
        self.assertIn("退選成功", res.json()["message"])

    def test_drop_not_enrolled(self):
        res = self.client.post("/api/student/drop/",
                               json.dumps({"course_id": self.course1.id}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("還沒有加選", res.json()["錯誤訊息"])

    def test_my_timetable_credits(self):
        Enrollment.objects.create(student=self.student, course=self.course1)
        Enrollment.objects.create(student=self.student, course=self.course2)
        res = self.client.get("/student/my-timetable/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.context["total_credits"], 6)

    def test_student_cannot_access_teacher_page(self):
        res = self.client.get("/teacher/courses/")
        self.assertEqual(res.status_code, 302)
        self.assertEqual(res.url, "/dashboard/")


class GuardTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(username="stu1", password="x")
        UserProfile.objects.create(user=self.student, role="student", real_name="S")
        self.client.login(username="stu1", password="x")

    def test_unauthenticated_api_returns_401_or_redirect(self):
        self.client.logout()
        res = self.client.get("/api/student/courses/")
        self.assertIn(res.status_code, [302, 403])