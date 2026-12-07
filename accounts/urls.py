
from django.urls import path

from .views import (
    RegisterView,
    EmailLoginView,
    UserProfileView,
    LogoutView,
    AdminDashboardView,
)

urlpatterns = [
    path("register/", RegisterView.as_view(), name="register"),
    path("login/", EmailLoginView.as_view(), name="login"),
    path("profile/", UserProfileView.as_view(), name="user-profile"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("admin/dashboard/", AdminDashboardView.as_view(), name="admin-dashboard"),
]
