import json

from django.contrib.auth.models import User
from django.test import TestCase

from login.models import UserProfile, SchoolClass

from .models import Course, CourseSchedule, Enrollment


class AdminTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(username="adm1", password="TestPass123")
        UserProfile.objects.create(user=self.admin, role="admin", real_name="管理者")
        self.teacher = User.objects.create_user(username="tch1", password="TestPass123")
        UserProfile.objects.create(user=self.teacher, role="teacher", real_name="老師")
        self.student = User.objects.create_user(username="stu1", password="TestPass123")
        self.sc = SchoolClass.objects.create(name="資管一甲")
        UserProfile.objects.create(user=self.student, role="student", real_name="小明",
                                   student_id="11356088", school_class=self.sc)
        self.client.login(username="adm1", password="TestPass123")

    def test_admin_panel_accessible(self):
        res = self.client.get("/admin-panel/")
        self.assertEqual(res.status_code, 200)

    def test_course_create(self):
        res = self.client.post("/api/admin/course/create/",
                               json.dumps({
                                   "course_code": "NEW01", "name": "新課",
                                   "credits": 3, "capacity": 30,
                                   "teacher_id": self.teacher.id,
                                   "is_open": True,
                                   "schedules": [{"weekday": 1, "period": 1}]
                               }),
                               content_type="application/json")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(Course.objects.filter(course_code="NEW01").exists())

    def test_course_create_duplicate_code(self):
        Course.objects.create(course_code="NEW01", name="舊課", credits=3, capacity=10)
        res = self.client.post("/api/admin/course/create/",
                               json.dumps({
                                   "course_code": "NEW01", "name": "新課",
                                   "credits": 3, "capacity": 30, "schedules": []
                               }),
                               content_type="application/json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("課號已存在", res.json()["錯誤訊息"])

    def test_course_create_invalid_teacher(self):
        res = self.client.post("/api/admin/course/create/",
                               json.dumps({
                                   "course_code": "X01", "name": "課",
                                   "credits": 3, "capacity": 10,
                                   "teacher_id": self.student.id, "schedules": []
                               }),
                               content_type="application/json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("老師角色", res.json()["錯誤訊息"])

    def test_course_delete_with_enrollments(self):
        course = Course.objects.create(course_code="DEL1", name="刪不掉", credits=2, capacity=5)
        Enrollment.objects.create(student=self.student, course=course)
        res = self.client.post(f"/api/admin/course/{course.id}/delete/",
                               json.dumps({}), content_type="application/json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("無法刪除", res.json()["錯誤訊息"])

    def test_course_delete_success(self):
        course = Course.objects.create(course_code="DEL2", name="可刪", credits=2, capacity=5)
        res = self.client.post(f"/api/admin/course/{course.id}/delete/",
                               json.dumps({}), content_type="application/json")
        self.assertEqual(res.status_code, 200)
        self.assertFalse(Course.objects.filter(id=course.id).exists())

    def test_user_create(self):
        res = self.client.post("/api/admin/user/create/",
                               json.dumps({
                                   "username": "newstu", "password": "NewPass123",
                                   "real_name": "新同學", "role": "student",
                                   "student_id": "99999999", "school_class_id": self.sc.id
                               }),
                               content_type="application/json")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(User.objects.filter(username="newstu").exists())

    def test_user_create_duplicate_username(self):
        res = self.client.post("/api/admin/user/create/",
                               json.dumps({
                                   "username": "adm1", "password": "NewPass123",
                                   "real_name": "重複", "role": "student",
                                   "student_id": "88888888", "school_class_id": self.sc.id
                               }),
                               content_type="application/json")
        self.assertEqual(res.status_code, 400)

    def test_change_role_cannot_change_self(self):
        res = self.client.post(f"/api/admin/user/{self.admin.id}/role/",
                               json.dumps({"role": "student"}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("不能修改自己", res.json()["錯誤訊息"])

    def test_change_role_success(self):
        res = self.client.post(f"/api/admin/user/{self.teacher.id}/role/",
                               json.dumps({"role": "student"}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 200)
        profile = UserProfile.objects.get(user=self.teacher)
        self.assertEqual(profile.role, "student")

    def test_reset_password_invalid(self):
        res = self.client.post(f"/api/admin/user/{self.student.id}/reset-password/",
                               json.dumps({"password": "weak"}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 400)

    def test_reset_password_success(self):
        res = self.client.post(f"/api/admin/user/{self.student.id}/reset-password/",
                               json.dumps({"password": "NewStrong1"}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 200)

    def test_enrollment_list(self):
        course = Course.objects.create(course_code="EN01", name="選課課", credits=2, capacity=10)
        Enrollment.objects.create(student=self.student, course=course)
        res = self.client.get("/api/admin/enrollments/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.json()["enrollments"]), 1)

    def test_force_add_success(self):
        course = Course.objects.create(course_code="FA01", name="強制課", credits=2, capacity=10)
        Enrollment.objects.create(student=self.student, course=course)
        stu2 = User.objects.create_user(username="stu2", password="x")
        UserProfile.objects.create(user=stu2, role="student", real_name="B")
        res = self.client.post("/api/admin/enroll/force-add/",
                               json.dumps({"username": "stu2", "course_id": course.id}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 200)
        self.assertIn("強制加選", res.json()["message"])

    def test_force_add_duplicate(self):
        course = Course.objects.create(course_code="FA02", name="重複課", credits=2, capacity=10)
        Enrollment.objects.create(student=self.student, course=course)
        res = self.client.post("/api/admin/enroll/force-add/",
                               json.dumps({"username": "stu1", "course_id": course.id}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 409)

    def test_force_drop(self):
        course = Course.objects.create(course_code="FD01", name="退選課", credits=2, capacity=10)
        e = Enrollment.objects.create(student=self.student, course=course)
        res = self.client.post("/api/admin/enroll/force-drop/",
                               json.dumps({"enrollment_id": e.id}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 200)
        self.assertFalse(Enrollment.objects.filter(id=e.id).exists())