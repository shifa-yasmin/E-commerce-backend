
from django.urls import path

from .views import (
    RegisterView,
    EmailLoginView,
    CookieTokenRefreshView,
    UserProfileView,
    LogoutView,
    AdminDashboardView,
)

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", EmailLoginView.as_view(), name="login"),
    path("token/refresh/", CookieTokenRefreshView.as_view(), name="token-refresh"),
    path("profile/", UserProfileView.as_view(), name="user-profile"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("admin/dashboard/", AdminDashboardView.as_view(), name="admin-dashboard"),
]
