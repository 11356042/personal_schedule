from django.urls import path
from . import views

app_name = "login"

urlpatterns = [
    path("register/", views.register_view, name="register"),
    path("login/", views.login_view, name="login"),
    path("api/login/", views.login_view, name="api_login"),
    path("me/", views.me_view, name="me"),
    path("account/", views.account_view, name="account"),
    path("api/account/update/", views.api_account_update, name="api_account_update"),
    path("api/account/password/", views.api_password_change, name="api_password_change"),
]
