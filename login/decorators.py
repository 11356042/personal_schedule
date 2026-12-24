from functools import wraps

from django.http import JsonResponse
from django.shortcuts import redirect

from .models import UserProfile


def role_required(*roles):
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            if not request.user.is_authenticated:
                if request.path.startswith("/api/"):
                    return JsonResponse(
                        {"錯誤訊息": "請先登入"}, status=401
                    )
                return redirect("/login/")
            try:
                profile = request.user.profile
            except UserProfile.DoesNotExist:
                if request.path.startswith("/api/"):
                    return JsonResponse(
                        {"錯誤訊息": "您沒有權限存取此功能"}, status=403
                    )
                return redirect("/dashboard/")
            if profile.role not in roles:
                if request.path.startswith("/api/"):
                    return JsonResponse(
                        {"錯誤訊息": "您沒有權限存取此功能"}, status=403
                    )
                return redirect("/dashboard/")
            return view_func(request, *args, **kwargs)
        return _wrapped
    return decorator