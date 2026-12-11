
from django.urls import path

from .views import (
    AdminProductDetailView,
    AdminProductListCreateView,
    ProductDetailView,
    ProductListView,
    CategoryListView,
)

urlpatterns = [

    # Admin product management
    path(
        "admin/",
        AdminProductListCreateView.as_view(),
        name="admin-product-list-create",
    ),
    path(
        "admin/<int:pk>/",
        AdminProductDetailView.as_view(),
        name="admin-product-detail",
    ),

    # Get all products
    path(
        "",
        ProductListView.as_view(),
        name="product-list"
    ),

    # Get product details
    path(
        "<int:pk>/",
        ProductDetailView.as_view(),
        name="product-detail"
    ),

    # Get all categories
    path(
        "categories/",
        CategoryListView.as_view(),
        name="category-list"
    ),
]
