import logging
from decimal import Decimal, ROUND_HALF_UP

import razorpay
import requests
from django.conf import settings
from django.db import DatabaseError, IntegrityError, transaction
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.authentication import JWTAuthentication

from orders.models import Order
from .models import Payment
from .serializers import PaymentDetailSerializer, PaymentHistorySerializer

logger = logging.getLogger(__name__)


def get_razorpay_client():
    key_id = (getattr(settings, "RAZORPAY_KEY_ID", "") or "").strip()
    key_secret = (getattr(settings, "RAZORPAY_KEY_SECRET", "") or "").strip()

    if not key_id or not key_secret:
        raise ValueError("Razorpay API keys are not configured.")

    return razorpay.Client(auth=(key_id, key_secret))


def to_paise(amount):
    return int(
        (Decimal(str(amount)) * 100).quantize(
            Decimal("1"),
            rounding=ROUND_HALF_UP,
        )
    )


class PaymentHistoryPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 50


# ==========================================
# CREATE RAZORPAY ORDER
# ==========================================
class CreatePaymentView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        order_id = request.data.get("order_id")

        if order_id is None or str(order_id).strip() == "":
            return Response(
                {"error": "order_id is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            order_id = int(order_id)
        except (TypeError, ValueError):
            return Response(
                {"error": "Invalid order_id."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            client = get_razorpay_client()
        except ValueError as exc:
            logger.error("Razorpay configuration error: %s", exc)
            return Response(
                {"error": "Payment gateway credentials are not configured."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        try:
            with transaction.atomic():
                order = (
                    Order.objects.select_for_update()
                    .filter(id=order_id, user=request.user)
                    .first()
                )

                if order is None:
                    return Response(
                        {"error": "Order not found."},
                        status=status.HTTP_404_NOT_FOUND,
                    )

                if order.payment_status == "paid":
                    return Response(
                        {"error": "This order has already been paid."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if order.status == "cancelled":
                    return Response(
                        {"error": "Cancelled orders cannot be paid."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                amount_paise = to_paise(order.total_amount)
                if amount_paise <= 0:
                    return Response(
                        {"error": "Invalid order amount."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                razorpay_order = client.order.create(
                    {
                        "amount": amount_paise,
                        "currency": "INR",
                        "receipt": order.order_number,
                    }
                )

                payment = Payment.objects.create(
                    user=request.user,
                    order=order,
                    razorpay_order_id=razorpay_order["id"],
                    amount=order.total_amount,
                    currency=razorpay_order.get("currency", "INR"),
                    payment_status="created",
                )

                order.razorpay_order_id = razorpay_order["id"]
                order.save(update_fields=["razorpay_order_id"])

            return Response(
                {
                    "key": settings.RAZORPAY_KEY_ID,
                    "razorpay_order_id": razorpay_order["id"],
                    "amount": razorpay_order["amount"],
                    "currency": razorpay_order.get("currency", "INR"),
                    "canila_order_id": order.id,
                    "order_number": order.order_number,
                    "payment_id": payment.id,
                },
                status=status.HTTP_201_CREATED,
            )

        except razorpay.errors.BadRequestError as exc:
            logger.warning("Razorpay bad request: %s", exc)
            return Response(
                {"error": str(exc) or "Invalid Razorpay order request."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except (
            razorpay.errors.GatewayError,
            razorpay.errors.ServerError,
            requests.exceptions.RequestException,
        ) as exc:
            logger.error("Razorpay connection/gateway error: %s", exc)
            return Response(
                {"error": "Unable to connect to Razorpay payment gateway."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except (DatabaseError, IntegrityError) as exc:
            logger.exception("Database error creating payment: %s", exc)
            return Response(
                {"error": "Database error while creating payment record."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        except Exception as exc:
            logger.exception("Unexpected Razorpay create error: %s", exc)
            return Response(
                {"error": "Unable to create Razorpay payment order."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


# ==========================================
# VERIFY RAZORPAY PAYMENT
# ==========================================
class VerifyPaymentView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        canila_order_id = request.data.get("canila_order_id")
        razorpay_order_id = (request.data.get("razorpay_order_id") or "").strip()
        razorpay_payment_id = (request.data.get("razorpay_payment_id") or "").strip()
        razorpay_signature = (request.data.get("razorpay_signature") or "").strip()

        if not all([razorpay_order_id, razorpay_payment_id, razorpay_signature]):
            return Response(
                {
                    "error": (
                        "razorpay_order_id, razorpay_payment_id, and "
                        "razorpay_signature are required."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            client = get_razorpay_client()
        except ValueError as exc:
            logger.error("Razorpay configuration error: %s", exc)
            return Response(
                {"error": "Payment gateway credentials are not configured."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        try:
            with transaction.atomic():
                payment = (
                    Payment.objects.select_for_update()
                    .select_related("order")
                    .filter(
                        razorpay_order_id=razorpay_order_id,
                        user=request.user,
                    )
                    .first()
                )

                if payment is None:
                    return Response(
                        {"error": "Payment record not found."},
                        status=status.HTTP_404_NOT_FOUND,
                    )

                order = Order.objects.select_for_update().get(pk=payment.order_id)

                if canila_order_id is not None and str(canila_order_id).strip() != "":
                    try:
                        if int(canila_order_id) != order.id:
                            return Response(
                                {"error": "Order ID does not match payment record."},
                                status=status.HTTP_400_BAD_REQUEST,
                            )
                    except (TypeError, ValueError):
                        return Response(
                            {"error": "Invalid canila_order_id."},
                            status=status.HTTP_400_BAD_REQUEST,
                        )

                if payment.payment_status == "paid" or order.payment_status == "paid":
                    return Response(
                        {"error": "This payment has already been verified."},
                        status=status.HTTP_409_CONFLICT,
                    )

                duplicate_payment = (
                    Payment.objects.filter(razorpay_payment_id=razorpay_payment_id)
                    .exclude(pk=payment.pk)
                    .exists()
                )
                if duplicate_payment:
                    return Response(
                        {"error": "Duplicate Razorpay payment ID."},
                        status=status.HTTP_409_CONFLICT,
                    )

                # 1. Verify Razorpay signature using backend secret
                try:
                    client.utility.verify_payment_signature(
                        {
                            "razorpay_order_id": razorpay_order_id,
                            "razorpay_payment_id": razorpay_payment_id,
                            "razorpay_signature": razorpay_signature,
                        }
                    )
                except razorpay.errors.SignatureVerificationError:
                    payment.payment_status = "failed"
                    payment.save(update_fields=["payment_status", "updated_at"])
                    return Response(
                        {"error": "Invalid Razorpay payment signature."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                # 2. Fetch payment details from Razorpay API
                rp_payment = client.payment.fetch(razorpay_payment_id)
                expected_amount = to_paise(order.total_amount)
                rp_method = rp_payment.get("method") or ""
                rp_status = rp_payment.get("status") or ""

                if rp_payment.get("order_id") != razorpay_order_id:
                    payment.payment_status = "failed"
                    payment.payment_method = rp_method
                    payment.save(
                        update_fields=["payment_status", "payment_method", "updated_at"]
                    )
                    return Response(
                        {"error": "Payment order ID does not match."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if int(rp_payment.get("amount", 0)) != expected_amount:
                    payment.payment_status = "failed"
                    payment.payment_method = rp_method
                    payment.save(
                        update_fields=["payment_status", "payment_method", "updated_at"]
                    )
                    return Response(
                        {"error": "Payment amount does not match order total."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if rp_payment.get("currency") != payment.currency:
                    payment.payment_status = "failed"
                    payment.payment_method = rp_method
                    payment.save(
                        update_fields=["payment_status", "payment_method", "updated_at"]
                    )
                    return Response(
                        {"error": "Invalid payment currency."},
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if rp_status == "authorized":
                    payment.payment_status = "authorized"
                    payment.payment_method = rp_method
                    payment.save(
                        update_fields=["payment_status", "payment_method", "updated_at"]
                    )
                    return Response(
                        {
                            "error": "Payment is authorized but not captured yet.",
                            "payment_status": rp_status,
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                if rp_status != "captured":
                    payment.payment_status = "failed"
                    payment.payment_method = rp_method
                    payment.save(
                        update_fields=["payment_status", "payment_method", "updated_at"]
                    )
                    return Response(
                        {
                            "error": "Payment is not captured.",
                            "payment_status": rp_status,
                        },
                        status=status.HTTP_400_BAD_REQUEST,
                    )

                # 3. Persist verified payment and update Canila Order
                payment.razorpay_payment_id = razorpay_payment_id
                payment.razorpay_signature = razorpay_signature
                payment.payment_method = rp_method
                payment.payment_status = "paid"
                payment.save(
                    update_fields=[
                        "razorpay_payment_id",
                        "razorpay_signature",
                        "payment_method",
                        "payment_status",
                        "updated_at",
                    ]
                )

                order.razorpay_payment_id = razorpay_payment_id
                order.payment_status = "paid"
                order.status = "confirmed"
                order.save(
                    update_fields=[
                        "razorpay_payment_id",
                        "payment_status",
                        "status",
                    ]
                )

            return Response(
                {
                    "message": "Payment verified successfully.",
                    "payment": PaymentDetailSerializer(payment).data,
                    "order": {
                        "id": order.id,
                        "order_number": order.order_number,
                        "total_amount": str(order.total_amount),
                        "status": order.status,
                        "payment_status": order.payment_status,
                        "shipping_address": order.shipping_address,
                    },
                },
                status=status.HTTP_200_OK,
            )

        except razorpay.errors.BadRequestError as exc:
            logger.warning("Razorpay verify bad request: %s", exc)
            return Response(
                {"error": str(exc) or "Invalid payment verification request."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except (
            razorpay.errors.GatewayError,
            razorpay.errors.ServerError,
            requests.exceptions.RequestException,
        ) as exc:
            logger.error("Razorpay connection/gateway error during verify: %s", exc)
            return Response(
                {"error": "Unable to connect to Razorpay for verification."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )
        except (DatabaseError, IntegrityError) as exc:
            logger.exception("Database error verifying payment: %s", exc)
            return Response(
                {"error": "Database error while updating payment record."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
        except Exception as exc:
            logger.exception("Unexpected Razorpay verify error: %s", exc)
            return Response(
                {"error": "Unable to verify Razorpay payment."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


# ==========================================
# PAYMENT DETAILS
# ==========================================
class PaymentDetailView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, payment_id):
        payment = (
            Payment.objects.select_related("order")
            .filter(id=payment_id, user=request.user)
            .first()
        )
        if payment is None:
            return Response(
                {"error": "Payment not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        serializer = PaymentDetailSerializer(payment)
        return Response(serializer.data, status=status.HTTP_200_OK)


# ==========================================
# PAYMENT HISTORY
# ==========================================
class PaymentHistoryView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        queryset = (
            Payment.objects.select_related("order")
            .filter(user=request.user)
            .order_by("-created_at")
        )
        paginator = PaymentHistoryPagination()
        page = paginator.paginate_queryset(queryset, request, view=self)
        serializer = PaymentHistorySerializer(page, many=True)
        return paginator.get_paginated_response(serializer.data)
