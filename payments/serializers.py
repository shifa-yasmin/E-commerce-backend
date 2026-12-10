from rest_framework import serializers

from .models import Payment


class PaymentDetailSerializer(serializers.ModelSerializer):
    order_id = serializers.IntegerField(source="order.id", read_only=True)
    order_number = serializers.CharField(
        source="order.order_number",
        read_only=True,
    )

    class Meta:
        model = Payment
        fields = [
            "id",
            "order_id",
            "order_number",
            "razorpay_order_id",
            "razorpay_payment_id",
            "amount",
            "currency",
            "payment_method",
            "payment_status",
            "created_at",
            "updated_at",
        ]
        read_only_fields = fields


class PaymentHistorySerializer(serializers.ModelSerializer):
    order_number = serializers.CharField(
        source="order.order_number",
        read_only=True,
    )

    class Meta:
        model = Payment
        fields = [
            "id",
            "order_number",
            "amount",
            "currency",
            "payment_method",
            "payment_status",
            "created_at",
        ]
        read_only_fields = fields
