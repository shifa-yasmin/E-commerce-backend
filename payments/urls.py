from django.urls import path

from .views import CreatePaymentView, PaymentDetailView, VerifyPaymentView

urlpatterns = [
    path("create/", CreatePaymentView.as_view(), name="payment-create"),
    path("verify/", VerifyPaymentView.as_view(), name="payment-verify"),
    path("<int:payment_id>/", PaymentDetailView.as_view(), name="payment-detail"),
]
