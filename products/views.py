
from django.db.models import ProtectedError, Q
from rest_framework import status
from rest_framework.generics import ListAPIView, RetrieveAPIView
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.authentication import CookieJWTAuthentication
from accounts.permissions import IsSuperUser
from .models import Product, Category
from .serializers import (
    AdminProductWriteSerializer,
    CategorySerializer,
    ProductSerializer,
)


class ProductListView(ListAPIView):
    serializer_class = ProductSerializer
    permission_classes = [AllowAny]

    def get_queryset(self):

        queryset = Product.objects.select_related(
            "category"
        ).filter(is_available=True)

        search = self.request.query_params.get("search")

        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) |
                Q(description__icontains=search)
            )

        category = self.request.query_params.get("category")

        if category:
            queryset = queryset.filter(
                category__name__iexact=category
            )
        min_price = self.request.query_params.get("min_price")
        if min_price:
            queryset = queryset.filter(
                price__gte=min_price
            )
        max_price = self.request.query_params.get("max_price")
        if max_price:
            queryset = queryset.filter(
                price__lte=max_price
            )

        return queryset


class ProductDetailView(RetrieveAPIView):
    queryset = Product.objects.select_related("category")
    serializer_class = ProductSerializer
    permission_classes = [AllowAny]


class CategoryListView(ListAPIView):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [AllowAny]


class AdminProductPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 50


class AdminProductListCreateView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsSuperUser]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request):
        queryset = Product.objects.select_related("category").order_by("-created_at")

        search = (request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(name__icontains=search) | Q(description__icontains=search)
            )

        category = (request.query_params.get("category") or "").strip()
        if category and category.lower() != "all":
            if category.isdigit():
                queryset = queryset.filter(category_id=int(category))
            else:
                queryset = queryset.filter(category__name__iexact=category)

        availability = (request.query_params.get("is_available") or "").strip().lower()
        if availability in ("true", "1", "available"):
            queryset = queryset.filter(is_available=True)
        elif availability in ("false", "0", "unavailable"):
            queryset = queryset.filter(is_available=False)

        paginator = AdminProductPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = ProductSerializer(page, many=True, context={"request": request})
        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        serializer = AdminProductWriteSerializer(data=request.data)
        if serializer.is_valid():
            product = serializer.save()
            read_serializer = ProductSerializer(product, context={"request": request})
            return Response(read_serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class AdminProductDetailView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsSuperUser]
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get(self, request, pk):
        product = Product.objects.select_related("category").filter(pk=pk).first()
        if product is None:
            return Response({"error": "Product not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(
            ProductSerializer(product, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )

    def patch(self, request, pk):
        product = Product.objects.select_related("category").filter(pk=pk).first()
        if product is None:
            return Response({"error": "Product not found."}, status=status.HTTP_404_NOT_FOUND)
        serializer = AdminProductWriteSerializer(
            product,
            data=request.data,
            partial=True,
        )
        if serializer.is_valid():
            product = serializer.save()
            return Response(
                ProductSerializer(product, context={"request": request}).data,
                status=status.HTTP_200_OK,
            )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        product = Product.objects.filter(pk=pk).first()
        if product is None:
            return Response({"error": "Product not found."}, status=status.HTTP_404_NOT_FOUND)
        try:
            product.delete()
        except ProtectedError:
            return Response(
                {
                    "error": (
                        "Cannot delete a product that is part of existing orders. "
                        "Mark it as unavailable instead."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )
        return Response(
            {"message": "Product deleted successfully."},
            status=status.HTTP_200_OK,
        )
