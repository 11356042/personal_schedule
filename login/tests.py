import json

from django.contrib.auth.hashers import check_password
from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import UserProfile
from .decorators import role_required


def post(client, path, payload):
    return client.post(path, json.dumps(payload), content_type="application/json")


class AuthTests(TestCase):
    REGISTER = "/register/"
    LOGIN = "/login/"
    API_LOGIN = "/api/login/"

    def register(self, password="Str0ng!Pass123", username="Alice"):
        return post(self.client, self.REGISTER,
                    {"username": username, "password": password,
                     "password_confirm": password,
                     "real_name": "測試員", "role": "teacher"})

    def test_password_is_stored_hashed(self):
        raw = "Str0ng!Pass123"
        self.assertEqual(self.register(raw).status_code, 200)
        user = User.objects.get(username="Alice")
        self.assertNotEqual(user.password, raw)
        self.assertNotIn(raw, user.password)
        self.assertTrue(user.password.startswith("pbkdf2_sha256$"))
        self.assertTrue(check_password(raw, user.password))

    def test_password_shorter_than_8_is_rejected(self):
        res = self.register(password="Ab1!xyz")  # 7 個字元
        self.assertEqual(res.status_code, 400)
        self.assertFalse(User.objects.exists())

    def test_password_with_8_chars_is_accepted(self):
        res = self.register(password="Ab1!xyz9")  # 剛好 8 個字元
        self.assertEqual(res.status_code, 200)

    def test_duplicate_username_ignoring_case_is_rejected(self):
        self.register(username="Alice")
        res = self.register(username="alice")
        self.assertEqual(res.status_code, 400)

    def test_login_requires_exact_case(self):
        self.register()
        self.client.logout()
        wrong = post(self.client, self.LOGIN,
                     {"username": "alice", "password": "Str0ng!Pass123"})
        self.assertEqual(wrong.status_code, 401)
        right = post(self.client, self.LOGIN,
                     {"username": "Alice", "password": "Str0ng!Pass123"})
        self.assertEqual(right.status_code, 200)

    def test_login_password_is_case_sensitive(self):
        self.register()
        self.client.logout()
        res = post(self.client, self.LOGIN,
                   {"username": "Alice", "password": "str0ng!pass123"})
        self.assertEqual(res.status_code, 401)

    def test_login_page_renders_html_on_get(self):
        res = self.client.get(self.LOGIN)
        self.assertEqual(res.status_code, 200)
        self.assertTemplateUsed(res, "login.html")
        self.assertContains(res, "CampusFlow")

    def test_api_login_with_account_field_success(self):
        self.register(username="11356088")
        self.client.logout()
        res = post(self.client, self.API_LOGIN,
                   {"account": "11356088", "password": "Str0ng!Pass123", "remember": True})
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["message"], "登入成功")
        self.assertEqual(data["user"]["account"], "11356088")
        self.assertEqual(data["redirect_url"], "/teacher/timetable/")

    def test_timetable_requires_login_and_redirects_to_login(self):
        res = self.client.get("/timetable/")
        self.assertEqual(res.status_code, 302)
        self.assertTrue(res.url.startswith("/login/"))

    def test_timetable_accessible_after_login(self):
        self.register(username="11356088")
        post(self.client, self.API_LOGIN,
             {"account": "11356088", "password": "Str0ng!Pass123"})
        res = self.client.get("/timetable/")
        self.assertEqual(res.status_code, 200)
        self.assertTemplateUsed(res, "timetable.html")


class RBACTests(TestCase):
    def _make_user(self, username, role, password="TestPass123"):
        user = User.objects.create_user(username=username, password=password)
        UserProfile.objects.create(user=user, role=role, real_name=username)
        return user

    def test_student_login_redirects_to_student_dashboard(self):
        self._make_user("stu1", "student")
        self.client.login(username="stu1", password="TestPass123")
        res = self.client.post("/api/login/",
                               json.dumps({"account": "stu1", "password": "TestPass123"}),
                               content_type="application/json")
        self.assertEqual(res.json()["redirect_url"], "/student/dashboard/")

    def test_teacher_login_redirects_to_teaching_timetable(self):
        self._make_user("tch1", "teacher")
        res = self.client.post("/api/login/",
                               json.dumps({"account": "tch1", "password": "TestPass123"}),
                               content_type="application/json")
        self.assertEqual(res.json()["redirect_url"], "/teacher/timetable/")

    def test_admin_login_redirects_to_admin_panel(self):
        self._make_user("adm1", "admin")
        res = self.client.post("/api/login/",
                               json.dumps({"account": "adm1", "password": "TestPass123"}),
                               content_type="application/json")
        self.assertEqual(res.json()["redirect_url"], "/admin-panel/")

    def test_role_required_page_redirects_wrong_role(self):
        from django.test import RequestFactory
        from django.http import HttpResponse

        self._make_user("stu1", "student")
        factory = RequestFactory()

        @role_required("admin")
        def api_view(request):
            return HttpResponse("ok")

        request = factory.get("/api/student/courses/")
        request.user = User.objects.get(username="stu1")
        resp = api_view(request)
        self.assertEqual(resp.status_code, 403)
        data = json.loads(resp.content)
        self.assertIn("\u932f\u8aa4\u8a0a\u606f", data)

    def test_role_required_page_path_redirects(self):
        from django.test import RequestFactory
        from django.http import HttpResponse

        self._make_user("stu1", "student")
        factory = RequestFactory()

        @role_required("admin")
        def page_view(request):
            return HttpResponse("admin only")

        request = factory.get("/student/courses/")
        request.user = User.objects.get(username="stu1")
        resp = page_view(request)
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(resp.url, "/dashboard/")
