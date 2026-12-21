import json

from django.contrib.auth import authenticate, login, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET

from .forms import RegisterForm
from .models import SchoolClass, UserProfile


def _home_url(user):
    try:
        role = user.profile.role
        if role == "admin":
            return "/admin-panel/"
        if role == "student":
            return "/student/dashboard/"
        if role == "teacher":
            return "/teacher/timetable/"
    except UserProfile.DoesNotExist:
        pass
    return "/dashboard/"


"""解析請求內容，必須是 JSON 物件，否則回傳 None"""
def _parse_json(request):
    try:
        data = json.loads(request.body or b"{}")
    except (json.JSONDecodeError, UnicodeDecodeError):
        return None
    return data if isinstance(data, dict) else None


"""動態取得使用者的 Profile 資料"""
def _user_data(user):
    try:
        profile = user.profile
    except UserProfile.DoesNotExist:
        profile = None

    role = profile.role if profile else "student"

    data = {
        "username": user.username,
        "account": user.username,
        "role": role,
        "role_display": profile.get_role_display() if profile else "學生",
    }

    if role == "teacher":
        data["real_name"] = (
            profile.real_name or user.username
        ) if profile else user.username
        if profile:
            data["office_location"] = profile.office_location
            data["office_phone"] = profile.office_phone
            data["office_hours"] = profile.office_hours
            data["department_name"] = profile.department.name if profile.department else ""

    else:
        data["real_name"] = (
            profile.real_name or user.username
        ) if profile else user.username
        data["student_id"] = (
            profile.student_id or ""
        ) if profile else ""

        data["class_name"] = (
            profile.school_class.name
            if profile and profile.school_class
            else ""
        )
        if profile:
            data["department_name"] = profile.department.name if profile.department else ""
            data["grade"] = profile.grade
            data["advisor_name"] = profile.advisor_name
            data["enrollment_year"] = profile.enrollment_year
            data["program_type"] = profile.program_type

    data["email"] = user.email
    data["avatar"] = profile.avatar.url if profile and profile.avatar else ""

    return data


"""把表單錯誤整理成 {欄位: [錯誤原因, ...]} 的格式"""
def _form_errors(form):
    return {
        field: [e["message"] for e in errors]
        for field, errors in form.errors.get_json_data().items()
    }


INVALID_JSON_MSG = "請求內容不是有效的 JSON 物件，請檢查是否漏掉引號、逗號或大括號"


"""
註冊帳號
支援 GET (顯示註冊頁面) 與 POST (處理註冊邏輯)
註冊成功後不進行自動登入，引導使用者重導向至登入頁
"""
@csrf_exempt
def register_view(request):
    if request.method == "GET":
        if request.user.is_authenticated:
            return redirect(_home_url(request.user))
        school_classes = SchoolClass.objects.all()
        return render(request, "login.html", {"school_classes": school_classes})

    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    is_json = request.content_type == "application/json" or not request.POST
    if is_json:
        data = _parse_json(request)
        if data is None:
            return JsonResponse({"錯誤訊息": INVALID_JSON_MSG}, status=400)
    else:
        data = request.POST.dict()

    # 允許前端使用 account 欄位註冊
    if "username" not in data and "account" in data:
        data["username"] = data["account"]

    # 處理前端傳來的 school_class (可以是 ID 或班級名稱)
    raw_class = data.get("school_class")
    if raw_class:
        if isinstance(raw_class, int) or (isinstance(raw_class, str) and raw_class.isdigit()):
            school_class_obj = SchoolClass.objects.filter(id=int(raw_class)).first()
        else:
            school_class_obj = SchoolClass.objects.filter(name=raw_class).first()
        data["school_class"] = school_class_obj.id if school_class_obj else None

    form = RegisterForm(data)
    if not form.is_valid():
        msg = _form_errors(form)
        if is_json:
            return JsonResponse({"錯誤訊息": msg}, status=400)
        return render(request, "login.html", {"error": msg, "school_classes": SchoolClass.objects.all()})

    # 建立帳號與 UserProfile，但不執行 login()，保持未登入狀態
    user = form.save()

    # 回傳 JSON 提示，指示重導向至登入頁面
    if is_json:
        return JsonResponse({
            "message": "註冊成功！請使用新帳號進行登入。",
            "redirect_url": "/login/"
        }, status=200)
    return redirect("/login/")


"""
登入帳號
支援 GET (顯示 login.html 頁面) 與 POST (處理登入認證)
"""
@csrf_exempt
def login_view(request):
    if request.method == "GET":
        if request.user.is_authenticated:
            return redirect(_home_url(request.user))
        school_classes = SchoolClass.objects.all()
        return render(request, "login.html", {"school_classes": school_classes})
    
    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    is_json = request.content_type == "application/json" or not request.POST
    if is_json:
        data = _parse_json(request)
        if data is None:
            return JsonResponse({"錯誤訊息": INVALID_JSON_MSG}, status=400)
    else:
        data = request.POST.dict()

    username = data.get("username") or data.get("account")
    password = data.get("password")

    missing = []
    if not username:
        missing.append("account" if "account" in data and "username" not in data else "username")
    if not password:
        missing.append("password")

    if missing:
        msg = f"缺少必填欄位：{'、'.join(missing)}"
        if is_json:
            return JsonResponse({"錯誤訊息": msg}, status=400)
        return render(request, "login.html", {"error": msg, "school_classes": SchoolClass.objects.all()})

    if not isinstance(username, str) or not isinstance(password, str):
        msg = "username 與 password 的值必須是字串"
        if is_json:
            return JsonResponse({"錯誤訊息": msg}, status=400)
        return render(request, "login.html", {"error": msg, "school_classes": SchoolClass.objects.all()})

    user = authenticate(request, username=username, password=password)

    if user is None or user.username != username:
        msg = "登入失敗：帳號不存在或密碼錯誤"
        if is_json:
            return JsonResponse({"錯誤訊息": msg}, status=401)
        return render(request, "login.html", {"error": msg, "school_classes": SchoolClass.objects.all()})

    login(request, user)

    # 記住帳號 (remember / rememberAccount)
    remember = data.get("remember") or data.get("rememberAccount")
    if remember and str(remember).lower() not in ("false", "0", "null", "undefined"):
        request.session.set_expiry(1209600)  # 兩週
    else:
        request.session.set_expiry(0)        # 瀏覽器關閉即過期

    if is_json:
        return JsonResponse({
            "message": "登入成功",
            "user": _user_data(user),
            "redirect_url": _home_url(user)
        })
    return redirect(_home_url(user))


@require_GET
def me_view(request):
    if not request.user.is_authenticated:
        return JsonResponse({"錯誤訊息": "請先登入"}, status=401)
    return JsonResponse(_user_data(request.user))


@login_required
def account_view(request):
    return render(request, "account.html", {"account": _user_data(request.user)})


@login_required
def api_account_update(request):
    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    user = request.user
    new_username = (request.POST.get("username") or "").strip()

    if new_username and new_username != user.username:
        if len(new_username) < 3 or len(new_username) > 20:
            return JsonResponse({"錯誤訊息": "帳號長度需為 3-20 字元"}, status=400)
        from django.contrib.auth.models import User as UserModel
        if UserModel.objects.filter(username__iexact=new_username).exclude(id=user.id).exists():
            return JsonResponse({"錯誤訊息": "此帳號已被使用"}, status=400)
        user.username = new_username
        user.save()

    avatar = request.FILES.get("avatar")
    if avatar:
        content_type = avatar.content_type or ""
        if not content_type.startswith("image/"):
            return JsonResponse({"錯誤訊息": "大頭貼僅支援圖片檔案"}, status=400)
        try:
            profile = user.profile
        except UserProfile.DoesNotExist:
            profile = UserProfile.objects.create(user=user, role="student")
        profile.avatar = avatar
        profile.save()

    return JsonResponse({"message": "帳號設定已更新", "user": _user_data(user)})


@login_required
def api_password_change(request):
    if request.method != "POST":
        return JsonResponse({"錯誤訊息": "不支援的請求方法"}, status=405)

    data = _parse_json(request)
    if data is None:
        return JsonResponse({"錯誤訊息": INVALID_JSON_MSG}, status=400)

    old_password = data.get("old_password") or ""
    new_password = data.get("new_password") or ""
    confirm_password = data.get("confirm_password") or ""

    if not request.user.check_password(old_password):
        return JsonResponse({"錯誤訊息": "目前密碼錯誤"}, status=400)
    if len(new_password) < 8 or len(new_password) > 50:
        return JsonResponse({"錯誤訊息": "新密碼長度需為 8-50 字元"}, status=400)
    if new_password != confirm_password:
        return JsonResponse({"錯誤訊息": "新密碼與確認密碼不一致"}, status=400)
    if old_password == new_password:
        return JsonResponse({"錯誤訊息": "新密碼不可與目前密碼相同"}, status=400)

    request.user.set_password(new_password)
    request.user.save()
    update_session_auth_hash(request, request.user)
    return JsonResponse({"message": "密碼已變更"})