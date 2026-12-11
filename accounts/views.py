
from django.conf import settings
from django.contrib.auth.models import User
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import TruncMonth

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated

from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.views import TokenObtainPairView

from orders.models import Order, OrderItem
from products.models import Category, Product
from .models import UserProfile
from .permissions import IsSuperUser
from .serializers import (
    RegisterSerializer,
    EmailTokenObtainPairSerializer,
    UserProfileSerializer,
    AdminUserSerializer,
)
from .authentication import CookieJWTAuthentication


# --------------------------------------------------
# COOKIE CONFIGURATION
# --------------------------------------------------

REFRESH_COOKIE_NAME = "refresh"

COOKIE_PATH = "/api/"
COOKIE_SAMESITE = "Lax"
COOKIE_SECURE = not settings.DEBUG


# --------------------------------------------------
# SET REFRESH TOKEN COOKIE
# --------------------------------------------------

def set_refresh_cookie(response, refresh_token):

    if refresh_token:

        response.set_cookie(
            key=REFRESH_COOKIE_NAME,
            value=str(refresh_token),
            httponly=True,
            secure=COOKIE_SECURE,
            samesite=COOKIE_SAMESITE,
            path=COOKIE_PATH,
        )


# --------------------------------------------------
# CLEAR REFRESH TOKEN COOKIE
# --------------------------------------------------

def clear_auth_cookies(response):

    response.delete_cookie(
        key=REFRESH_COOKIE_NAME,
        path=COOKIE_PATH,
        samesite=COOKIE_SAMESITE,
    )


# --------------------------------------------------
# USER REGISTRATION
# --------------------------------------------------

class RegisterView(APIView):

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):

        serializer = RegisterSerializer(data=request.data)

        if serializer.is_valid():

            user = serializer.save()

            return Response(
                {
                    "message": "User registered successfully",
                    "user": RegisterSerializer(user).data,
                },
                status=status.HTTP_201_CREATED,
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )


# --------------------------------------------------
# EMAIL LOGIN
# ACCESS TOKEN -> RESPONSE
# REFRESH TOKEN -> HTTPONLY COOKIE
# --------------------------------------------------

class EmailLoginView(TokenObtainPairView):

    authentication_classes = []
    permission_classes = [AllowAny]

    serializer_class = EmailTokenObtainPairSerializer

    def post(self, request, *args, **kwargs):

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        access_token = serializer.validated_data["access"]
        refresh_token = serializer.validated_data["refresh"]

        response = Response(
            {
                "message": "Login successful",
                "access": str(access_token),
            },
            status=status.HTTP_200_OK,
        )

        set_refresh_cookie(response, refresh_token)

        return response


# --------------------------------------------------
# REFRESH ACCESS TOKEN
# REFRESH TOKEN IS READ FROM HTTPONLY COOKIE
# --------------------------------------------------

class CookieTokenRefreshView(APIView):

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):

        refresh_token = request.COOKIES.get(REFRESH_COOKIE_NAME)

        if not refresh_token:

            return Response(
                {"error": "Refresh token cookie not found"},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        serializer = TokenRefreshSerializer(
            data={"refresh": refresh_token}
        )

        try:

            serializer.is_valid(raise_exception=True)

            access_token = serializer.validated_data["access"]
            new_refresh_token = serializer.validated_data.get("refresh")

            response = Response(
                {
                    "message": "Token refreshed successfully",
                    "access": str(access_token),
                },
                status=status.HTTP_200_OK,
            )

            # Update cookie if refresh-token rotation is enabled.
            if new_refresh_token:
                set_refresh_cookie(response, new_refresh_token)

            return response

        except Exception:

            response = Response(
                {
                    "error": "Refresh token is invalid or expired",
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

            clear_auth_cookies(response)

            return response


# --------------------------------------------------
# USER PROFILE
# --------------------------------------------------

class UserProfileView(APIView):

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):

        profile, _ = UserProfile.objects.get_or_create(
            user=request.user
        )

        serializer = UserProfileSerializer(profile)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )

    def patch(self, request):

        profile, _ = UserProfile.objects.get_or_create(
            user=request.user
        )

        serializer = UserProfileSerializer(
            profile,
            data=request.data,
            partial=True,
        )

        if serializer.is_valid():

            serializer.save()

            return Response(
                serializer.data,
                status=status.HTTP_200_OK,
            )

        return Response(
            serializer.errors,
            status=status.HTTP_400_BAD_REQUEST,
        )


# --------------------------------------------------
# USER LOGOUT
# --------------------------------------------------

class LogoutView(APIView):

    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):

        refresh_token = request.COOKIES.get(REFRESH_COOKIE_NAME)

        if refresh_token:

            try:

                token = RefreshToken(refresh_token)
                token.blacklist()

            except Exception:
                pass

        response = Response(
            {
                "message": "Logout successful",
            },
            status=status.HTTP_200_OK,
        )

        clear_auth_cookies(response)

        return response


# --------------------------------------------------
# ADMIN DASHBOARD (OVERVIEW + USER MANAGEMENT)
# --------------------------------------------------

class AdminPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 50


class AdminDashboardView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsSuperUser]

    def get(self, request):
        total_users = User.objects.count()
        active_users = User.objects.filter(is_active=True).count()
        total_products = Product.objects.count()
        total_categories = Category.objects.count()

        total_orders = Order.objects.count()
        pending_orders = Order.objects.filter(status="pending").count()
        completed_orders = Order.objects.filter(status="delivered").count()
        cancelled_orders = Order.objects.filter(status="cancelled").count()

        revenue_agg = Order.objects.filter(payment_status="paid").aggregate(
            total=Sum("total_amount")
        )
        total_revenue = float(revenue_agg["total"] or 0)

        recent_orders_qs = (
            Order.objects.select_related("user")
            .order_by("-created_at")[:5]
        )
        recent_orders = [
            {
                "id": o.id,
                "order_number": o.order_number,
                "customer_name": o.user.get_full_name() or o.user.username,
                "customer_email": o.user.email,
                "total_amount": float(o.total_amount),
                "status": o.status,
                "payment_status": o.payment_status,
                "created_at": o.created_at,
            }
            for o in recent_orders_qs
        ]

        recent_users_qs = User.objects.order_by("-date_joined")[:5]
        recent_registrations = [
            {
                "id": u.id,
                "username": u.username,
                "email": u.email,
                "is_active": u.is_active,
                "is_staff": u.is_staff,
                "is_superuser": u.is_superuser,
                "date_joined": u.date_joined,
            }
            for u in recent_users_qs
        ]

        monthly_qs = (
            Order.objects.exclude(status="cancelled")
            .annotate(month=TruncMonth("created_at"))
            .values("month")
            .annotate(
                revenue=Sum("total_amount"),
                orders=Count("id"),
            )
            .order_by("month")
        )
        monthly_revenue = [
            {
                "month": row["month"].strftime("%b %Y") if row["month"] else "Unknown",
                "revenue": float(row["revenue"] or 0),
                "orders": row["orders"],
            }
            for row in monthly_qs
        ]

        best_sellers_qs = (
            OrderItem.objects.exclude(order__status="cancelled")
            .values("product_id", "product__name", "product__category__name")
            .annotate(
                units_sold=Sum("quantity"),
                revenue=Sum(F("price") * F("quantity")),
            )
            .order_by("-units_sold")[:5]
        )
        best_selling_products = [
            {
                "product_id": row["product_id"],
                "name": row["product__name"],
                "category": row["product__category__name"] or "Uncategorized",
                "units_sold": row["units_sold"] or 0,
                "revenue": float(row["revenue"] or 0),
            }
            for row in best_sellers_qs
        ]

        return Response(
            {
                "total_users": total_users,
                "active_users": active_users,
                "total_products": total_products,
                "total_categories": total_categories,
                "total_orders": total_orders,
                "pending_orders": pending_orders,
                "completed_orders": completed_orders,
                "cancelled_orders": cancelled_orders,
                "total_revenue": total_revenue,
                "recent_orders": recent_orders,
                "recent_registrations": recent_registrations,
                "monthly_revenue": monthly_revenue,
                "sales_analytics": monthly_revenue,
                "best_selling_products": best_selling_products,
            },
            status=status.HTTP_200_OK,
        )


class AdminUserListView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsSuperUser]

    def get(self, request):
        queryset = User.objects.select_related("profile").order_by("-date_joined")

        search = (request.query_params.get("search") or "").strip()
        if search:
            queryset = queryset.filter(
                Q(username__icontains=search)
                | Q(email__icontains=search)
                | Q(first_name__icontains=search)
                | Q(last_name__icontains=search)
            )

        status_filter = (request.query_params.get("status") or "").strip().lower()
        if status_filter == "active":
            queryset = queryset.filter(is_active=True)
        elif status_filter == "inactive":
            queryset = queryset.filter(is_active=False)

        paginator = AdminPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = AdminUserSerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)


class AdminUserDetailView(APIView):
    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsSuperUser]

    def get(self, request, pk):
        user = User.objects.select_related("profile").filter(pk=pk).first()
        if user is None:
            return Response(
                {"error": "User not found."},
                status=status.HTTP_404_NOT_FOUND,
            )
        return Response(AdminUserSerializer(user).data, status=status.HTTP_200_OK)

    def patch(self, request, pk):
        user = User.objects.select_related("profile").filter(pk=pk).first()
        if user is None:
            return Response(
                {"error": "User not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        if "is_superuser" in request.data or "is_staff" in request.data:
            return Response(
                {"error": "Superuser and staff privileges cannot be modified here."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if "is_active" not in request.data:
            return Response(
                {"error": "is_active field is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if user.is_superuser or user.email.lower() == "admin@gmail.com" or user.id == request.user.id:
            return Response(
                {"error": "Main administrator account cannot be deactivated."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        is_active = request.data.get("is_active")
        if not isinstance(is_active, bool):
            return Response(
                {"error": "is_active must be a boolean."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        user.is_active = is_active
        user.save(update_fields=["is_active"])
        return Response(AdminUserSerializer(user).data, status=status.HTTP_200_OK)



# from django.shortcuts import get_object_or_404

# from rest_framework.views import APIView
# from rest_framework.response import Response
# from rest_framework import status
# from rest_framework.permissions import AllowAny, IsAuthenticated, IsAdminUser

# from rest_framework_simplejwt.authentication import JWTAuthentication
# from rest_framework_simplejwt.tokens import RefreshToken
# from rest_framework_simplejwt.views import TokenObtainPairView

# from .models import UserProfile
# from .serializers import (
#     RegisterSerializer,
#     EmailTokenObtainPairSerializer,
#     UserProfileSerializer,
# )


# # -----------------------------
# # USER REGISTRATION
# # -----------------------------
# class RegisterView(APIView):

#     permission_classes = [AllowAny]

#     def post(self, request):
#         serializer = RegisterSerializer(data=request.data)

#         if serializer.is_valid():
#             user = serializer.save()

#             return Response(
#                 {
#                     "message": "User registered successfully",
#                     "user": RegisterSerializer(user).data,
#                 },
#                 status=status.HTTP_201_CREATED,
#             )

#         return Response(
#             serializer.errors,
#             status=status.HTTP_400_BAD_REQUEST,
#         )


# # -----------------------------
# # EMAIL LOGIN
# # -----------------------------
# class EmailLoginView(TokenObtainPairView):

#     permission_classes = [AllowAny]
#     serializer_class = EmailTokenObtainPairSerializer


# # -----------------------------
# # USER PROFILE
# # -----------------------------
# class UserProfileView(APIView):

#     authentication_classes = [JWTAuthentication]
#     permission_classes = [IsAuthenticated]

#     def get(self, request):
#         profile, _ = UserProfile.objects.get_or_create(user=request.user)
#         serializer = UserProfileSerializer(profile)
#         return Response(serializer.data, status=status.HTTP_200_OK)

#     def patch(self, request):
#         profile, _ = UserProfile.objects.get_or_create(user=request.user)
#         serializer = UserProfileSerializer(
#             profile,
#             data=request.data,
#             partial=True,
#         )
#         if serializer.is_valid():
#             serializer.save()
#             return Response(serializer.data, status=status.HTTP_200_OK)

#         return Response(
#             serializer.errors,
#             status=status.HTTP_400_BAD_REQUEST,
#         )


# # -----------------------------
# # USER LOGOUT
# # -----------------------------
# from rest_framework.views import APIView
# from rest_framework.response import Response
# from rest_framework import status
# from rest_framework.permissions import IsAuthenticated
# from rest_framework_simplejwt.tokens import RefreshToken
# from rest_framework.exceptions import ValidationError


# class LogoutView(APIView):
#     permission_classes = [IsAuthenticated]

#     def post(self, request):
#         refresh_token = request.data.get("refresh")

#         if not refresh_token:
#             return Response(
#                 {"error": "Refresh token is required"},
#                 status=status.HTTP_400_BAD_REQUEST
#             )

#         try:
#             token = RefreshToken(refresh_token)
#             token.blacklist()

#             return Response(
#                 {"message": "Logout successful"},
#                 status=status.HTTP_200_OK
#             )

#         except Exception:
#             return Response(
#                 {"error": "Invalid or expired refresh token"},
#                 status=status.HTTP_400_BAD_REQUEST
#             )
# # -----------------------------
# # ADMIN DASHBOARD
# # -----------------------------
# class AdminDashboardView(APIView):

#     authentication_classes = [JWTAuthentication]
#     permission_classes = [IsAdminUser]

#     def get(self, request):

#         return Response(
#             {
#                 "message": "Welcome admin",
#                 "username": request.user.username,
#             },
#             status=status.HTTP_200_OK,
#         )
