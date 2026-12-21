from django.contrib.auth.models import User
from django.db import IntegrityError
from django.test import TestCase

from .models import Course, CourseSchedule, Enrollment


class ModelTests(TestCase):
    def setUp(self):
        self.teacher = User.objects.create_user(username="t1", password="x")
        self.student1 = User.objects.create_user(username="s1", password="x")
        self.student2 = User.objects.create_user(username="s2", password="x")
        self.course = Course.objects.create(
            course_code="TEST01",
            name="測試課程",
            credits=3,
            capacity=2,
            teacher=self.teacher,
        )
        CourseSchedule.objects.create(course=self.course, weekday=1, period=1)
        CourseSchedule.objects.create(course=self.course, weekday=1, period=2)

    def test_create_course_and_schedules(self):
        self.assertEqual(self.course.schedules.count(), 2)
        self.assertEqual(str(self.course), "TEST01 測試課程")

    def test_enrollment_success(self):
        Enrollment.objects.create(student=self.student1, course=self.course)
        Enrollment.objects.create(student=self.student2, course=self.course)
        self.assertEqual(self.course.enrollments.count(), 2)

    def test_duplicate_enrollment_raises(self):
        Enrollment.objects.create(student=self.student1, course=self.course)
        with self.assertRaises(IntegrityError):
            Enrollment.objects.create(student=self.student1, course=self.course)

    def test_duplicate_schedule_raises(self):
        with self.assertRaises(IntegrityError):
            CourseSchedule.objects.create(course=self.course, weekday=1, period=1)