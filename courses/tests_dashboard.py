from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import TestCase

from .models import Course, CourseSchedule, Enrollment


class DashboardTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(username="stu", password="x")
        from login.models import UserProfile
        UserProfile.objects.create(user=self.student, role="student", real_name="Stu")

        self.teacher = User.objects.create_user(username="tch", password="x")
        UserProfile.objects.create(user=self.teacher, role="teacher", real_name="Tch")

        self.admin = User.objects.create_user(username="adm", password="x")
        UserProfile.objects.create(user=self.admin, role="admin", real_name="Adm")

        self.course = Course.objects.create(
            course_code="CS01", name="資料結構", credits=3, capacity=30,
            teacher=self.teacher,
        )
        CourseSchedule.objects.create(course=self.course, weekday=3, period=2)

    @patch("courses.views.get_today_weekday", return_value=3)
    def test_student_sees_today_courses(self, mock_wd):
        Enrollment.objects.create(student=self.student, course=self.course)
        self.client.login(username="stu", password="x")
        res = self.client.get("/dashboard/")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "資料結構")

    @patch("courses.views.get_today_weekday", return_value=3)
    def test_teacher_sees_today_teaching(self, mock_wd):
        Enrollment.objects.create(student=self.student, course=self.course)
        self.client.login(username="tch", password="x")
        res = self.client.get("/dashboard/")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "資料結構")
        self.assertContains(res, "1 人")

    @patch("courses.views.get_today_weekday", return_value=3)
    def test_admin_redirected_to_admin_panel(self, mock_wd):
        self.client.login(username="adm", password="x")
        res = self.client.get("/dashboard/")
        self.assertEqual(res.status_code, 302)
        self.assertEqual(res.url, "/admin-panel/")

    @patch("courses.views.get_today_weekday", return_value=None)
    def test_weekend_shows_empty_state(self, mock_wd):
        self.client.login(username="stu", password="x")
        res = self.client.get("/dashboard/")
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, "今日無課程")