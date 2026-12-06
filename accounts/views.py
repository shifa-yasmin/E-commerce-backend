from django.shortcuts import render

# Create your views here.
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny,IsAuthenticated
from rest_framework_simplejwt.tokens import RefreshToken
from .serializers import RegisterSerializer


class RegisterView(APIView):
    permission_classes=[AllowAny]
    def post(self,request):
        serializer=RegisterSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response({
                "message":"User register successfully",
                "user":serializer.data
            },status=status.HTTP_201_CREATED)
        return Response(
            serializer.errors,status=status.HTTP_400_BAD_REQUEST
        )

class ProfileView(APIView):
    permission_classes=[IsAuthenticated]
    def get(self,request):
        return Response({
            "id":request.user.id,
            "username":request.user.username,
            "email":request.user.email
        })
class LogoutView(APIView):
    permission_classes=[IsAuthenticated]
    def post(self,request):
        try:
            refresh_token=request.data.get("refresh")
            if not refresh_token:
                return Response(
                     {"error": "Refresh token required"},
                    status=status.HTTP_400_BAD_REQUEST
                )
            token=RefreshToken(refresh_token)
            token.blacklist()
            return Response({
                "message":"Logout successful"
            })
        except Exception:
            return Response(
                {"error":"Invalid refresh token"},
                status=status.HTTP_400_BAD_REQUEST
            )