
from django.contrib import admin
from django.urls import path, include

from accounts.views import (
    RegisterView,
    EmailLoginView,
    CookieTokenRefreshView,
    UserProfileView,
    LogoutView,
    AdminDashboardView,
    AdminUserListView,
    AdminUserDetailView,
)
from payments.views import PaymentHistoryView

urlpatterns = [

    # Django Admin
    path("admin/", admin.site.urls),

    # Authentication
    path("api/register/", RegisterView.as_view(), name="register"),
    path("api/login/", EmailLoginView.as_view(), name="login"),
    path(
        "api/token/refresh/",
        CookieTokenRefreshView.as_view(),
        name="token_refresh"
    ),
    path("api/profile/", UserProfileView.as_view(), name="profile"),
    path("api/logout/", LogoutView.as_view(), name="logout"),

    # Admin Dashboard & Users
    path(
        "api/admin/dashboard/",
        AdminDashboardView.as_view(),
        name="admin-dashboard"
    ),
    path(
        "api/admin/users/",
        AdminUserListView.as_view(),
        name="admin-users",
    ),
    path(
        "api/admin/users/<int:pk>/",
        AdminUserDetailView.as_view(),
        name="admin-user-detail",
    ),

    # Products and Categories
    path("api/products/", include("products.urls")),

    # Cart
    path("api/cart/", include("cart.urls")),

    # Wishlist
    path("api/wishlist/", include("wishlist.urls")),

    # Orders
    path("api/orders/", include("orders.urls")),

    # Payments
    path("api/payment/", include("payments.urls")),
    path("api/payments/", PaymentHistoryView.as_view(), name="payment-history"),
]
