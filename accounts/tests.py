from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient


class SecureJWTCookieAuthTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user_payload = {
            "username": "jwt_cookie_user",
            "email": "jwtcookie@example.com",
            "password": "StrongPassword123!",
        }

    def test_register_login_cookie_refresh_profile_and_logout_flow(self):
        # 1. Register user
        reg_res = self.client.post("/api/register/", self.user_payload, format="json")
        self.assertEqual(reg_res.status_code, status.HTTP_201_CREATED)

        # 2. Login -> returns access in JSON, sets HttpOnly refresh cookie, no refresh in JSON
        login_res = self.client.post(
            "/api/login/",
            {
                "email": self.user_payload["email"],
                "password": self.user_payload["password"],
            },
            format="json",
        )
        self.assertEqual(login_res.status_code, status.HTTP_200_OK)
        self.assertIn("access", login_res.data)
        self.assertNotIn("refresh", login_res.data)
        self.assertIn("refresh", login_res.cookies)

        refresh_cookie = login_res.cookies["refresh"]
        self.assertTrue(refresh_cookie["httponly"])
        self.assertEqual(refresh_cookie["samesite"], "Lax")
        self.assertEqual(refresh_cookie["path"], "/api/")
        first_refresh_value = refresh_cookie.value

        # 3. Access protected endpoints with Authorization: Bearer <access>
        access_token = login_res.data["access"]
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {access_token}")

        profile_res = self.client.get("/api/profile/")
        self.assertEqual(profile_res.status_code, status.HTTP_200_OK)
        self.assertEqual(profile_res.data["email"], self.user_payload["email"])

        cart_res = self.client.get("/api/cart/")
        self.assertEqual(cart_res.status_code, status.HTTP_200_OK)

        wishlist_res = self.client.get("/api/wishlist/")
        self.assertEqual(wishlist_res.status_code, status.HTTP_200_OK)

        orders_res = self.client.get("/api/orders/")
        self.assertEqual(orders_res.status_code, status.HTTP_200_OK)

        # 4. Refresh access token using HttpOnly refresh cookie (even with expired/missing header)
        self.client.credentials()
        refresh_res = self.client.post("/api/token/refresh/")
        self.assertEqual(refresh_res.status_code, status.HTTP_200_OK)
        self.assertIn("access", refresh_res.data)
        self.assertNotIn("refresh", refresh_res.data)
        self.assertIn("refresh", refresh_res.cookies)
        rotated_refresh_value = refresh_res.cookies["refresh"].value
        self.assertNotEqual(rotated_refresh_value, first_refresh_value)

        # Verify new access token works
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {refresh_res.data['access']}"
        )
        profile_res_2 = self.client.get("/api/profile/")
        self.assertEqual(profile_res_2.status_code, status.HTTP_200_OK)

        # 5. Logout -> blacklists refresh token and clears refresh cookie
        logout_res = self.client.post("/api/logout/")
        self.assertEqual(logout_res.status_code, status.HTTP_200_OK)
        self.assertEqual(logout_res.cookies["refresh"].value, "")

        # 6. Refresh after logout -> 401
        self.client.cookies["refresh"] = rotated_refresh_value
        after_logout_refresh = self.client.post("/api/token/refresh/")
        self.assertEqual(after_logout_refresh.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(after_logout_refresh.cookies["refresh"].value, "")

    def test_refresh_without_cookie_returns_401(self):
        res = self.client.post("/api/token/refresh/")
        self.assertEqual(res.status_code, status.HTTP_401_UNAUTHORIZED)
