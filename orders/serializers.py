
from rest_framework import serializers
from .models import Order, OrderItem
from products.serializers import ProductSerializer

class OrderItemSerializer(serializers.ModelSerializer):
    product = ProductSerializer(read_only=True)
    subtotal = serializers.ReadOnlyField()
    class Meta:
        model = OrderItem
        fields = [
            "id",
            "product",
            "quantity",
            "price",
            "subtotal",
        ]
class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    item_count = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "id",
            "order_number",
            "total_amount",
            "status",
            "payment_status",
            "shipping_address",
            "created_at",
            "item_count",
            "items",
        ]

    def get_item_count(self, obj):
        return sum(item.quantity for item in obj.items.all())


class AdminOrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    item_count = serializers.SerializerMethodField()
    customer_name = serializers.SerializerMethodField()
    customer_email = serializers.EmailField(source="user.email", read_only=True)
    payment_method = serializers.SerializerMethodField()

    class Meta:
        model = Order
        fields = [
            "id",
            "order_number",
            "customer_name",
            "customer_email",
            "total_amount",
            "status",
            "payment_status",
            "payment_method",
            "shipping_address",
            "razorpay_order_id",
            "razorpay_payment_id",
            "created_at",
            "item_count",
            "items",
        ]

    def get_item_count(self, obj):
        return sum(item.quantity for item in obj.items.all())

    def get_customer_name(self, obj):
        return obj.user.get_full_name() or obj.user.username

    def get_payment_method(self, obj):
        latest_payment = obj.payments.order_by("-created_at").first()
        if latest_payment and latest_payment.payment_method:
            return latest_payment.payment_method.upper()
        if obj.razorpay_order_id:
            return "Razorpay"
        return "COD"
