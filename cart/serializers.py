from rest_framework import serializers
from .models import Cart,CartItem
from products.serializers import ProductSerializer

class CartItemSerializer(serializers.ModelSerializer):
    product=ProductSerializer(read_only=True)
    subtotal=serializers.SerializerMethodField()

    class Meta:
        model=CartItem
        fields=["id","product","quantity","subtotel",]

    def get_subtotal(self,obj):
        return obj.product.price*obj.quantity
class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    total = serializers.SerializerMethodField()
    class Meta:
        model=Cart
        fields=["id","items","totel","created_at",]
    def get_total(self, obj):
        total = sum(
            (item.product.price * item.quantity for item in obj.items.all()),
            start=0
        )
        return total