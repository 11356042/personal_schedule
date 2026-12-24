import json
from datetime import date

from django.contrib.auth.models import User
from django.test import TestCase

from login.models import UserProfile, Department, SchoolClass, OfficeHour

from .models import (
    Announcement,
    Course,
    CourseSchedule,
    Enrollment,
    Semester,
    WithdrawalRequest,
)


class CampusFlowPageTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(username="stu1", password="TestPass123")
        UserProfile.objects.create(user=self.student, role="student", real_name="小明")
        self.semester = Semester.objects.create(
            academic_year="115", term=1,
            start_date=date(2026, 9, 1), end_date=date(2027, 1, 31),
            enrollment_open=True, withdrawal_deadline=date(2026, 12, 31),
            is_current=True,
        )
        self.client.login(username="stu1", password="TestPass123")

    def test_dashboard_page(self):
        res = self.client.get("/student/dashboard/")
        self.assertEqual(res.status_code, 200)
        self.assertTemplateUsed(res, "student_dashboard.html")
        self.assertContains(res, "系上公告")

    def test_selection_page(self):
        res = self.client.get("/student/courses/")
        self.assertEqual(res.status_code, 200)
        self.assertTemplateUsed(res, "student_selection.html")
        self.assertContains(res, "只顯示不衝堂課程")

    def test_withdrawal_page(self):
        res = self.client.get("/student/withdrawal/")
        self.assertEqual(res.status_code, 200)
        self.assertTemplateUsed(res, "student_withdrawal.html")
        self.assertContains(res, "退選申請期限")

    def test_dashboard_shows_closed_banner_when_locked(self):
        self.semester.enrollment_open = False
        self.semester.save()
        res = self.client.get("/student/courses/")
        self.assertContains(res, "當前非選課期間")


class ClassScheduleAPITests(TestCase):
    def setUp(self):
        self.dept = Department.objects.create(code="IM", name="資訊管理系")
        self.sc = SchoolClass.objects.create(name="資管一甲", department=self.dept, grade=1)
        self.teacher = User.objects.create_user(username="tch1", password="x")
        UserProfile.objects.create(user=self.teacher, role="teacher", real_name="陳大明")

        self.semester = Semester.objects.create(
            academic_year="115", term=1,
            start_date=date(2026, 9, 1), end_date=date(2027, 1, 31),
            enrollment_open=True, is_current=True,
        )
        self.course = Course.objects.create(
            course_code="CS101", name="程式設計", credits=3, capacity=50,
            teacher=self.teacher, semester=self.semester,
            department=self.dept, grade_levels="1", min_open=0,
        )
        CourseSchedule.objects.create(course=self.course, weekday=1, period=1)
        CourseSchedule.objects.create(course=self.course, weekday=1, period=2)

        self.student = User.objects.create_user(username="stu1", password="x")
        UserProfile.objects.create(user=self.student, role="student", real_name="小明")
        self.client.login(username="stu1", password="x")

    def test_class_options(self):
        res = self.client.get("/api/schedule/class-options/")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(any(c["name"] == "資管一甲" for c in data["classes"]))

    def test_class_schedule_cells(self):
        res = self.client.get(f"/api/schedule/class/?semester_id={self.semester.id}&class_id={self.sc.id}")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        cells = data["cells"]
        match = [c for c in cells if c["weekday"] == 1 and c["period"] == 1]
        self.assertEqual(match[0]["course_name"], "程式設計")

    def test_teacher_options(self):
        res = self.client.get("/api/schedule/teacher-options/")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertTrue(any(t["name"] == "陳大明" for t in data["teachers"]))

    def test_teacher_schedule_includes_office_hour(self):
        OfficeHour.objects.create(teacher=self.teacher, weekday=3, period=6)
        res = self.client.get(f"/api/schedule/teacher/?teacher_id={self.teacher.id}")
        self.assertEqual(res.status_code, 200)
        data = res.json()
        cells = data["cells"]
        course_cell = [c for c in cells if c["weekday"] == 1 and c["period"] == 1]
        self.assertEqual(course_cell[0]["course_type"], "elective")
        office_cell = [c for c in cells if c["weekday"] == 3 and c["period"] == 6]
        self.assertEqual(office_cell[0]["course_type"], "office")


class WithdrawalFlowTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(username="stu1", password="TestPass123")
        UserProfile.objects.create(user=self.student, role="student", real_name="小明")
        self.semester = Semester.objects.create(
            academic_year="115", term=1,
            start_date=date(2026, 9, 1), end_date=date(2027, 1, 31),
            enrollment_open=True, withdrawal_deadline=date(2026, 12, 31),
            is_current=True,
        )
        # 3 門 5 學分、不同星期的課，總計 15 學分
        self.courses = []
        for i, weekday in enumerate([1, 2, 3]):
            c = Course.objects.create(
                course_code=f"W{i}", name=f"停修測試課{i}", credits=5, capacity=50,
                semester=self.semester,
            )
            CourseSchedule.objects.create(course=c, weekday=weekday, period=1)
            Enrollment.objects.create(student=self.student, course=c)
            self.courses.append(c)
        self.client.login(username="stu1", password="TestPass123")

    def test_withdrawal_request_success_and_review(self):
        eid = Enrollment.objects.get(course=self.courses[0]).id
        res = self.client.post("/student/api/withdrawal/request/",
                               json.dumps({"enrollment_id": eid, "reason": "衝堂"}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 200)
        wd = WithdrawalRequest.objects.get(enrollment_id=eid)
        self.assertEqual(wd.status, "pending")

        admin = User.objects.create_user(username="adm", password="x")
        UserProfile.objects.create(user=admin, role="admin", real_name="管理員")
        self.client.login(username="adm", password="x")
        res = self.client.post(f"/api/admin/withdrawal/{wd.id}/review/",
                               json.dumps({"action": "approve"}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 200)
        wd.refresh_from_db()
        self.assertEqual(wd.status, "approved")
        self.assertEqual(wd.enrollment.status, "withdrawn")

        res = self.client.post(f"/api/admin/withdrawal/{wd.id}/review/",
                               json.dumps({"action": "approve"}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 409)

    def test_withdrawal_duplicate_request(self):
        eid = Enrollment.objects.get(course=self.courses[0]).id
        self.client.post("/student/api/withdrawal/request/",
                         json.dumps({"enrollment_id": eid, "reason": "衝堂"}),
                         content_type="application/json")
        res = self.client.post("/student/api/withdrawal/request/",
                               json.dumps({"enrollment_id": eid, "reason": "衝堂"}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 409)

    def test_withdrawal_credit_floor_blocks(self):
        # 15 學分停修 1 門 5 學分 → 剩 10，符合 9 學分下限；再停第 2 門 → 5 < 9 擋下
        eid1 = Enrollment.objects.get(course=self.courses[0]).id
        eid2 = Enrollment.objects.get(course=self.courses[1]).id
        res = self.client.post("/student/api/withdrawal/request/",
                               json.dumps({"enrollment_id": eid1, "reason": "衝堂"}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 200)
        res = self.client.post("/student/api/withdrawal/request/",
                               json.dumps({"enrollment_id": eid2, "reason": "衝堂"}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("最低下限", res.json()["錯誤訊息"])

    def test_withdrawal_after_deadline_blocked(self):
        self.semester.withdrawal_deadline = date(2020, 1, 1)
        self.semester.save()
        eid = Enrollment.objects.get(course=self.courses[0]).id
        res = self.client.post("/student/api/withdrawal/request/",
                               json.dumps({"enrollment_id": eid, "reason": "衝堂"}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 403)

    def test_withdrawal_rejected_keeps_enrollment(self):
        eid = Enrollment.objects.get(course=self.courses[0]).id
        self.client.post("/student/api/withdrawal/request/",
                         json.dumps({"enrollment_id": eid, "reason": "衝堂"}),
                         content_type="application/json")
        wd = WithdrawalRequest.objects.get(enrollment_id=eid)

        admin = User.objects.create_user(username="adm", password="x")
        UserProfile.objects.create(user=admin, role="admin", real_name="管理員")
        self.client.login(username="adm", password="x")
        res = self.client.post(f"/api/admin/withdrawal/{wd.id}/review/",
                               json.dumps({"action": "reject"}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 200)
        wd.refresh_from_db()
        self.assertEqual(wd.status, "rejected")
        self.assertEqual(wd.enrollment.status, "enrolled")


class EnrollmentToggleTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(username="adm", password="x")
        UserProfile.objects.create(user=self.admin, role="admin", real_name="管理員")
        self.student = User.objects.create_user(username="stu1", password="x")
        UserProfile.objects.create(user=self.student, role="student", real_name="小明")
        self.teacher = User.objects.create_user(username="tch", password="x")
        UserProfile.objects.create(user=self.teacher, role="teacher", real_name="王老師")
        self.semester = Semester.objects.create(
            academic_year="115", term=1,
            start_date=date(2026, 9, 1), end_date=date(2027, 1, 31),
            enrollment_open=True, is_current=True,
        )
        self.course = Course.objects.create(
            course_code="T1", name="開關課", credits=3, capacity=50, teacher=self.teacher
        )

    def test_toggle_closes_enrollment_for_students(self):
        self.client.login(username="adm", password="x")
        res = self.client.post("/api/admin/semester/enrollment-toggle/",
                               json.dumps({"open": False}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 200)
        self.semester.refresh_from_db()
        self.assertFalse(self.semester.enrollment_open)

        self.client.login(username="stu1", password="x")
        res = self.client.post("/api/student/enroll/",
                               json.dumps({"course_id": self.course.id}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 403)

    def test_toggle_requires_admin(self):
        self.client.login(username="stu1", password="x")
        res = self.client.post("/api/admin/semester/enrollment-toggle/",
                               json.dumps({"open": False}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 403)


class AdminAPIGuardTests(TestCase):
    def setUp(self):
        self.student = User.objects.create_user(username="stu1", password="x")
        UserProfile.objects.create(user=self.student, role="student", real_name="小明")
        self.client.login(username="stu1", password="x")

    def test_student_cannot_use_admin_apis(self):
        for url in ["/api/admin/enrollments/", "/api/admin/withdrawals/"]:
            res = self.client.get(url)
            self.assertEqual(res.status_code, 403, url)

    def test_student_cannot_create_course(self):
        res = self.client.post("/api/admin/course/create/",
                               json.dumps({"course_code": "HAK", "name": "駭客課",
                                           "credits": 3, "capacity": 5}),
                               content_type="application/json")
        self.assertEqual(res.status_code, 403)