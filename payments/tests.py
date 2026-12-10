import hashlib
import hmac
from decimal import Decimal
from unittest.mock import MagicMock, patch

import razorpay
from django.conf import settings
from django.contrib.auth.models import User
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from orders.models import Order
from payments.models import Payment


def generate_razorpay_signature(order_id: str, payment_id: str, secret: str) -> str:
    payload = f"{order_id}|{payment_id}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), payload, hashlib.sha256).hexdigest()


class PaymentIntegrationTests(TestCase):
    def setUp(self):
        self.user_a = User.objects.create_user(
            username="buyer_a",
            email="buyer_a@example.com",
            password="StrongPassword123!",
        )
        self.user_b = User.objects.create_user(
            username="buyer_b",
            email="buyer_b@example.com",
            password="StrongPassword123!",
        )

        self.order_a = Order.objects.create(
            user=self.user_a,
            total_amount=Decimal("499.00"),
            shipping_address="Kondotty, Malappuram, Kerala 673638",
            status="pending",
            payment_status="pending",
        )
        self.order_b = Order.objects.create(
            user=self.user_b,
            total_amount=Decimal("250.00"),
            shipping_address="Kozhikode, Kerala 673001",
            status="pending",
            payment_status="pending",
        )

        self.client_a = APIClient()
        token_a = str(RefreshToken.for_user(self.user_a).access_token)
        self.client_a.credentials(HTTP_AUTHORIZATION=f"Bearer {token_a}")

        self.client_b = APIClient()
        token_b = str(RefreshToken.for_user(self.user_b).access_token)
        self.client_b.credentials(HTTP_AUTHORIZATION=f"Bearer {token_b}")

        self.anon_client = APIClient()

    def test_unauthenticated_requests_rejected(self):
        res_create = self.anon_client.post(
            "/api/payment/create/", {"order_id": self.order_a.id}, format="json"
        )
        res_verify = self.anon_client.post("/api/payment/verify/", {}, format="json")
        res_history = self.anon_client.get("/api/payments/")
        self.assertEqual(res_create.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(res_verify.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(res_history.status_code, status.HTTP_401_UNAUTHORIZED)

    @patch("payments.views.get_razorpay_client")
    def test_create_payment_order_stores_record_in_db(self, mock_get_client):
        mock_client = MagicMock()
        mock_client.order.create.return_value = {
            "id": "order_test_1001",
            "amount": 49900,
            "currency": "INR",
        }
        mock_get_client.return_value = mock_client

        res = self.client_a.post(
            "/api/payment/create/",
            {"order_id": self.order_a.id, "amount": 1},  # tampered amount ignored
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["razorpay_order_id"], "order_test_1001")
        self.assertEqual(res.data["amount"], 49900)
        self.assertEqual(res.data["currency"], "INR")
        self.assertEqual(res.data["canila_order_id"], self.order_a.id)
        self.assertNotIn("RAZORPAY_KEY_SECRET", str(res.data))

        payment = Payment.objects.get(razorpay_order_id="order_test_1001")
        self.assertEqual(payment.user, self.user_a)
        self.assertEqual(payment.order, self.order_a)
        self.assertEqual(payment.amount, Decimal("499.00"))
        self.assertEqual(payment.payment_status, "created")

        self.order_a.refresh_from_db()
        self.assertEqual(self.order_a.razorpay_order_id, "order_test_1001")

    @patch("payments.views.get_razorpay_client")
    def test_verify_payment_success_and_prevent_duplicate_replay(self, mock_get_client):
        secret = settings.RAZORPAY_KEY_SECRET or "test_secret_123"
        real_utility = razorpay.Client(auth=("rzp_test_key", secret)).utility

        mock_client = MagicMock()
        mock_client.utility = real_utility
        mock_client.order.create.return_value = {
            "id": "order_test_2002",
            "amount": 49900,
            "currency": "INR",
        }
        mock_client.payment.fetch.return_value = {
            "id": "pay_test_2002",
            "order_id": "order_test_2002",
            "amount": 49900,
            "currency": "INR",
            "status": "captured",
            "method": "upi",
        }
        mock_get_client.return_value = mock_client

        create_res = self.client_a.post(
            "/api/payment/create/",
            {"order_id": self.order_a.id},
            format="json",
        )
        self.assertEqual(create_res.status_code, status.HTTP_201_CREATED)

        signature = generate_razorpay_signature("order_test_2002", "pay_test_2002", secret)
        verify_res = self.client_a.post(
            "/api/payment/verify/",
            {
                "razorpay_order_id": "order_test_2002",
                "razorpay_payment_id": "pay_test_2002",
                "razorpay_signature": signature,
            },
            format="json",
        )
        self.assertEqual(verify_res.status_code, status.HTTP_200_OK)

        payment = Payment.objects.get(razorpay_order_id="order_test_2002")
        self.assertEqual(payment.razorpay_payment_id, "pay_test_2002")
        self.assertEqual(payment.payment_status, "paid")
        self.assertEqual(payment.payment_method, "upi")

        self.order_a.refresh_from_db()
        self.assertEqual(self.order_a.payment_status, "paid")
        self.assertEqual(self.order_a.status, "confirmed")
        self.assertEqual(self.order_a.razorpay_payment_id, "pay_test_2002")

        # Duplicate replay attempt
        replay_res = self.client_a.post(
            "/api/payment/verify/",
            {
                "razorpay_order_id": "order_test_2002",
                "razorpay_payment_id": "pay_test_2002",
                "razorpay_signature": signature,
            },
            format="json",
        )
        self.assertEqual(replay_res.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(Payment.objects.filter(razorpay_payment_id="pay_test_2002").count(), 1)

    @patch("payments.views.get_razorpay_client")
    def test_invalid_signature_marks_payment_failed_and_keeps_order_unpaid(
        self, mock_get_client
    ):
        secret = settings.RAZORPAY_KEY_SECRET or "test_secret_123"
        real_utility = razorpay.Client(auth=("rzp_test_key", secret)).utility

        mock_client = MagicMock()
        mock_client.utility = real_utility
        mock_client.order.create.return_value = {
            "id": "order_test_3003",
            "amount": 49900,
            "currency": "INR",
        }
        mock_get_client.return_value = mock_client

        self.client_a.post(
            "/api/payment/create/", {"order_id": self.order_a.id}, format="json"
        )

        bad_verify = self.client_a.post(
            "/api/payment/verify/",
            {
                "razorpay_order_id": "order_test_3003",
                "razorpay_payment_id": "pay_test_3003",
                "razorpay_signature": "tampered_signature",
            },
            format="json",
        )
        self.assertEqual(bad_verify.status_code, status.HTTP_400_BAD_REQUEST)

        payment = Payment.objects.get(razorpay_order_id="order_test_3003")
        self.assertEqual(payment.payment_status, "failed")
        self.order_a.refresh_from_db()
        self.assertEqual(self.order_a.payment_status, "pending")

    @patch("payments.views.get_razorpay_client")
    def test_amount_mismatch_keeps_order_unpaid(self, mock_get_client):
        secret = settings.RAZORPAY_KEY_SECRET or "test_secret_123"
        real_utility = razorpay.Client(auth=("rzp_test_key", secret)).utility

        mock_client = MagicMock()
        mock_client.utility = real_utility
        mock_client.order.create.return_value = {
            "id": "order_test_4004",
            "amount": 49900,
            "currency": "INR",
        }
        mock_client.payment.fetch.return_value = {
            "id": "pay_test_4004",
            "order_id": "order_test_4004",
            "amount": 100,  # Mismatched amount
            "currency": "INR",
            "status": "captured",
            "method": "card",
        }
        mock_get_client.return_value = mock_client

        self.client_a.post(
            "/api/payment/create/", {"order_id": self.order_a.id}, format="json"
        )
        signature = generate_razorpay_signature("order_test_4004", "pay_test_4004", secret)
        res = self.client_a.post(
            "/api/payment/verify/",
            {
                "razorpay_order_id": "order_test_4004",
                "razorpay_payment_id": "pay_test_4004",
                "razorpay_signature": signature,
            },
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.order_a.refresh_from_db()
        self.assertEqual(self.order_a.payment_status, "pending")

    def test_payment_history_and_user_isolation(self):
        p_a = Payment.objects.create(
            user=self.user_a,
            order=self.order_a,
            razorpay_order_id="order_hist_a",
            razorpay_payment_id="pay_hist_a",
            amount=Decimal("499.00"),
            currency="INR",
            payment_method="card",
            payment_status="paid",
        )
        Payment.objects.create(
            user=self.user_b,
            order=self.order_b,
            razorpay_order_id="order_hist_b",
            razorpay_payment_id="pay_hist_b",
            amount=Decimal("250.00"),
            currency="INR",
            payment_method="upi",
            payment_status="paid",
        )

        # User A sees only User A's payment history
        hist_res = self.client_a.get("/api/payments/")
        self.assertEqual(hist_res.status_code, status.HTTP_200_OK)
        self.assertEqual(hist_res.data["count"], 1)
        self.assertEqual(
            hist_res.data["results"][0]["order_number"], self.order_a.order_number
        )

        # User A can view own payment detail
        detail_res = self.client_a.get(f"/api/payment/{p_a.id}/")
        self.assertEqual(detail_res.status_code, status.HTTP_200_OK)
        self.assertEqual(detail_res.data["order_number"], self.order_a.order_number)

        # User B cannot view User A's payment detail
        forbidden_res = self.client_b.get(f"/api/payment/{p_a.id}/")
        self.assertEqual(forbidden_res.status_code, status.HTTP_404_NOT_FOUND)
