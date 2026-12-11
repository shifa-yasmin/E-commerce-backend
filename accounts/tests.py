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


class RoleBasedAdminTests(TestCase):
    def setUp(self):
        from django.contrib.auth.models import User
        from products.models import Category, Product
        from orders.models import Order
        from decimal import Decimal

        self.superuser = User.objects.create_superuser(
            username="canila_admin",
            email="admin@gmail.com",
            password="AdminPassword123!",
        )
        self.staff_only = User.objects.create_user(
            username="staff_only",
            email="staff@example.com",
            password="StaffPassword123!",
            is_staff=True,
            is_superuser=False,
        )
        self.customer = User.objects.create_user(
            username="normal_customer",
            email="customer@example.com",
            password="CustomerPassword123!",
        )

        self.category = Category.objects.create(name="Desserts")
        self.product = Product.objects.create(
            category=self.category,
            name="Rose Tiramisu",
            description="Luxury pink tiramisu",
            price=Decimal("350.00"),
            stock=10,
            is_available=True,
        )
        self.order = Order.objects.create(
            user=self.customer,
            total_amount=Decimal("350.00"),
            shipping_address="Malappuram, Kerala",
            status="pending",
            payment_status="paid",
        )

    def _login(self, email, password):
        client = APIClient()
        res = client.post(
            "/api/login/",
            {"email": email, "password": password},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        client.credentials(HTTP_AUTHORIZATION=f"Bearer {res.data['access']}")
        return client

    def test_staff_only_and_customer_get_403_on_admin_apis(self):
        staff_client = self._login("staff@example.com", "StaffPassword123!")
        cust_client = self._login("customer@example.com", "CustomerPassword123!")

        admin_endpoints = [
            ("get", "/api/admin/dashboard/"),
            ("get", "/api/admin/users/"),
            ("get", "/api/products/admin/"),
            ("get", "/api/orders/admin/"),
        ]

        for method, url in admin_endpoints:
            self.assertEqual(
                getattr(staff_client, method)(url).status_code,
                status.HTTP_403_FORBIDDEN,
            )
            self.assertEqual(
                getattr(cust_client, method)(url).status_code,
                status.HTTP_403_FORBIDDEN,
            )

        # Public product browsing remains accessible
        anon = APIClient()
        self.assertEqual(anon.get("/api/products/").status_code, status.HTTP_200_OK)
        self.assertEqual(
            anon.get("/api/products/categories/").status_code,
            status.HTTP_200_OK,
        )

    def test_superuser_can_manage_overview_products_users_orders(self):
        admin_client = self._login("admin@gmail.com", "AdminPassword123!")

        # Profile exposes is_superuser=True
        prof = admin_client.get("/api/profile/")
        self.assertEqual(prof.status_code, status.HTTP_200_OK)
        self.assertTrue(prof.data["is_superuser"])

        # 1. Overview
        ov = admin_client.get("/api/admin/dashboard/")
        self.assertEqual(ov.status_code, status.HTTP_200_OK)
        self.assertEqual(ov.data["total_users"], 3)
        self.assertEqual(ov.data["total_products"], 1)
        self.assertEqual(ov.data["total_orders"], 1)
        self.assertEqual(ov.data["total_revenue"], 350.0)

        # 2. Products CRUD
        prod_create = admin_client.post(
            "/api/products/admin/",
            {
                "category": self.category.id,
                "name": "Pink Macaron",
                "description": "Rose macaron",
                "price": "199.00",
                "stock": 25,
                "is_available": True,
            },
            format="json",
        )
        self.assertEqual(prod_create.status_code, status.HTTP_201_CREATED)
        pid = prod_create.data["id"]

        prod_patch = admin_client.patch(
            f"/api/products/admin/{pid}/",
            {"price": "220.00"},
            format="json",
        )
        self.assertEqual(prod_patch.status_code, status.HTTP_200_OK)
        self.assertEqual(prod_patch.data["price"], "220.00")

        prod_del = admin_client.delete(f"/api/products/admin/{pid}/")
        self.assertEqual(prod_del.status_code, status.HTTP_200_OK)

        # 3. Users management & main admin protection
        users_res = admin_client.get("/api/admin/users/")
        self.assertEqual(users_res.status_code, status.HTTP_200_OK)
        self.assertNotIn("password", str(users_res.data))

        # Cannot deactivate main admin
        protect_res = admin_client.patch(
            f"/api/admin/users/{self.superuser.id}/",
            {"is_active": False},
            format="json",
        )
        self.assertEqual(protect_res.status_code, status.HTTP_400_BAD_REQUEST)

        # Cannot escalate privileges
        priv_res = admin_client.patch(
            f"/api/admin/users/{self.customer.id}/",
            {"is_superuser": True},
            format="json",
        )
        self.assertEqual(priv_res.status_code, status.HTTP_403_FORBIDDEN)

        # Can deactivate customer
        deact_res = admin_client.patch(
            f"/api/admin/users/{self.customer.id}/",
            {"is_active": False},
            format="json",
        )
        self.assertEqual(deact_res.status_code, status.HTTP_200_OK)
        self.assertFalse(deact_res.data["is_active"])

        # 4. Orders management
        ord_res = admin_client.patch(
            f"/api/orders/admin/{self.order.id}/",
            {"status": "shipped"},
            format="json",
        )
        self.assertEqual(ord_res.status_code, status.HTTP_200_OK)
        self.assertEqual(ord_res.data["status"], "shipped")
