from django.contrib import admin

# Register your models here.
from .models import Order,OrderItem

class OrderItemInline(admin.TabularInline):
    model=OrderItem
    extra=0
    readonly_fields=["product", "quantity", "price"]

@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ["id", "order_number","user", "total_amount","status","payment_status",
        "created_at",
    ]
    list_filter=["status","payment_status","created_at",]
    search_fields=["order_number","user__username",]
    readonly_fields=[ "order_number","total_amount","created_at",]
    inlines = [OrderItemInline]
@admin.register(OrderItem)
class OrderItemAdmin(admin.ModelAdmin):
    list_display = [ "id","order","product","quantity","price", ]