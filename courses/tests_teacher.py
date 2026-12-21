import json

from django.contrib.auth.models import User
from django.test import TestCase

from login.models import UserProfile

from .models import Course, CourseSchedule, Enrollment


class TeacherTests(TestCase):
    def setUp(self):
        self.teacher_a = User.objects.create_user(username="tcha", password="TestPass123")
        UserProfile.objects.create(user=self.teacher_a, role="teacher", real_name="老師A")

        self.teacher_b = User.objects.create_user(username="tchb", password="TestPass123")
        UserProfile.objects.create(user=self.teacher_b, role="teacher", real_name="老師B")

        self.student = User.objects.create_user(username="stu1", password="TestPass123")
        UserProfile.objects.create(user=self.student, role="student", real_name="小明", student_id="11356088")

        self.course_a = Course.objects.create(
            course_code="CS10", name="老師A的課", credits=3, capacity=30, teacher=self.teacher_a
        )
        CourseSchedule.objects.create(course=self.course_a, weekday=1, period=1)

        self.course_b = Course.objects.create(
            course_code="CS20", name="老師B的課", credits=2, capacity=20, teacher=self.teacher_b
        )

        Enrollment.objects.create(student=self.student, course=self.course_a)

    def test_teacher_courses_list(self):
        self.client.login(username="tcha", password="TestPass123")
        res = self.client.get("/teacher/courses/")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "老師A的課")
        self.assertNotContains(res, "老師B的課")

    def test_teacher_roster(self):
        self.client.login(username="tcha", password="TestPass123")
        res = self.client.get(f"/teacher/courses/{self.course_a.id}/roster/")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "小明")

    def test_roster_forbidden_for_other_teacher(self):
        self.client.login(username="tchb", password="TestPass123")
        res = self.client.get(f"/teacher/courses/{self.course_a.id}/roster/")
        self.assertEqual(res.status_code, 302)

    def test_grade_save_success(self):
        self.client.login(username="tcha", password="TestPass123")
        enrollment = Enrollment.objects.get(student=self.student, course=self.course_a)
        res = self.client.post("/api/teacher/grade/",
                               json.dumps({"enrollment_id": enrollment.id, "grade": 88, "note": "很棒"}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 200)
        enrollment.refresh_from_db()
        self.assertEqual(enrollment.grade, 88)
        self.assertEqual(enrollment.note, "很棒")

    def test_grade_blank_is_allowed(self):
        self.client.login(username="tcha", password="TestPass123")
        enrollment = Enrollment.objects.get(student=self.student, course=self.course_a)
        res = self.client.post("/api/teacher/grade/",
                               json.dumps({"enrollment_id": enrollment.id, "grade": "", "note": ""}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 200)
        enrollment.refresh_from_db()
        self.assertIsNone(enrollment.grade)

    def test_grade_invalid_value(self):
        self.client.login(username="tcha", password="TestPass123")
        enrollment = Enrollment.objects.get(student=self.student, course=self.course_a)
        res = self.client.post("/api/teacher/grade/",
                               json.dumps({"enrollment_id": enrollment.id, "grade": 101, "note": ""}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 400)

    def test_grade_other_teacher_forbidden(self):
        self.client.login(username="tchb", password="TestPass123")
        enrollment = Enrollment.objects.get(student=self.student, course=self.course_a)
        res = self.client.post("/api/teacher/grade/",
                               json.dumps({"enrollment_id": enrollment.id, "grade": 50, "note": ""}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 403)

    def test_grade_note_too_long(self):
        self.client.login(username="tcha", password="TestPass123")
        enrollment = Enrollment.objects.get(student=self.student, course=self.course_a)
        res = self.client.post("/api/teacher/grade/",
                               json.dumps({"enrollment_id": enrollment.id, "grade": 70, "note": "x" * 201}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 400)