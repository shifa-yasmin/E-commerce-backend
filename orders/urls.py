
from django.urls import path

from .views import (
    AdminOrderDetailView,
    AdminOrderListView,
    OrderCreateView,
    OrderHistoryView,
    OrderDetailView,
)

urlpatterns = [
    path("admin/", AdminOrderListView.as_view(), name="admin-order-list"),
    path("admin/<int:pk>/", AdminOrderDetailView.as_view(), name="admin-order-detail"),
    path("create/", OrderCreateView.as_view(), name="order-create"),
    path("", OrderHistoryView.as_view(), name="order-history"),
    path("<int:pk>/", OrderDetailView.as_view(), name="order-detail"),
]
