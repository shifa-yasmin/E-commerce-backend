

from django.conf import settings

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated, IsAdminUser

from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.views import TokenObtainPairView

from .models import UserProfile
from .serializers import (
    RegisterSerializer,
    EmailTokenObtainPairSerializer,
    UserProfileSerializer,
)
from .authentication import CookieJWTAuthentication


# --------------------------------------------------
# COOKIE CONFIGURATION
# --------------------------------------------------

ACCESS_COOKIE_NAME = "access"
REFRESH_COOKIE_NAME = "refresh"

COOKIE_PATH = "/api/"
COOKIE_SAMESITE = "Lax"
COOKIE_SECURE = not settings.DEBUG


# --------------------------------------------------
# SET AUTHENTICATION COOKIES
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
# CLEAR AUTHENTICATION COOKIES
# --------------------------------------------------

def clear_auth_cookies(response):
    response.delete_cookie(
        ACCESS_COOKIE_NAME,
        path=COOKIE_PATH,
        samesite=COOKIE_SAMESITE,
    )

    response.delete_cookie(
        REFRESH_COOKIE_NAME,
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
# EMAIL LOGIN - SAVE TOKENS IN COOKIES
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
# REFRESH ACCESS TOKEN USING REFRESH COOKIE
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
# ADMIN DASHBOARD
# --------------------------------------------------

class AdminDashboardView(APIView):

    authentication_classes = [CookieJWTAuthentication]
    permission_classes = [IsAdminUser]

    def get(self, request):

        return Response(
            {
                "message": "Welcome admin",
                "username": request.user.username,
            },
            status=status.HTTP_200_OK,
        )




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
