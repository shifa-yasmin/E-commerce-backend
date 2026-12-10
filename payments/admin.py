from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "user",
        "order",
        "razorpay_order_id",
        "razorpay_payment_id",
        "amount",
        "payment_status",
        "created_at",
    )
    list_filter = ("payment_status", "currency", "payment_method", "created_at")
    search_fields = (
        "razorpay_order_id",
        "razorpay_payment_id",
        "order__order_number",
        "user__username",
        "user__email",
    )
    readonly_fields = (
        "id",
        "user",
        "order",
        "razorpay_order_id",
        "razorpay_payment_id",
        "razorpay_signature",
        "amount",
        "currency",
        "payment_method",
        "payment_status",
        "created_at",
        "updated_at",
    )
    ordering = ("-created_at",)

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
