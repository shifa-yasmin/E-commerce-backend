
from django.db import transaction
from django.shortcuts import get_object_or_404

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication

from products.models import Product
from .models import Cart, CartItem
from .serializers import CartSerializer


class CartView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):
        cart, created = Cart.objects.get_or_create(
            user=request.user
        )

        serializer = CartSerializer(cart)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK
        )


class AddToCartView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):
        product_id = request.data.get("product_id")
        quantity = request.data.get("quantity", 1)

        if product_id is None:
            return Response(
                {"error": "product_id is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            quantity = int(quantity)
        except (TypeError, ValueError):
            return Response(
                {"error": "Quantity must be an integer"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if quantity < 1:
            return Response(
                {"error": "Quantity must be at least 1"},
                status=status.HTTP_400_BAD_REQUEST
            )

        product = get_object_or_404(
            Product,
            id=product_id
        )

        if not product.is_available:
            return Response(
                {"error": "Product is not available"},
                status=status.HTTP_400_BAD_REQUEST
            )

        with transaction.atomic():
            cart, created = Cart.objects.get_or_create(
                user=request.user
            )

            cart_item = CartItem.objects.filter(
                cart=cart,
                product=product
            ).first()

            new_quantity = quantity

            if cart_item:
                new_quantity += cart_item.quantity

            # Validate stock BEFORE saving
            if new_quantity > product.stock:
                return Response(
                    {
                        "error": (
                            f"Only {product.stock} items are available"
                        )
                    },
                    status=status.HTTP_400_BAD_REQUEST
                )

            if cart_item:
                cart_item.quantity = new_quantity
                cart_item.save(update_fields=["quantity"])
            else:
                CartItem.objects.create(
                    cart=cart,
                    product=product,
                    quantity=quantity
                )

        cart.refresh_from_db()

        return Response(
            {
                "message": "Product added to cart",
                "cart": CartSerializer(cart).data
            },
            status=status.HTTP_200_OK
        )


class UpdateCartItemView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def patch(self, request, pk):
        cart = get_object_or_404(
            Cart,
            user=request.user
        )

        cart_item = get_object_or_404(
            CartItem,
            id=pk,
            cart=cart
        )

        try:
            quantity = int(request.data.get("quantity"))
        except (TypeError, ValueError):
            return Response(
                {"error": "A valid quantity is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if quantity < 1:
            return Response(
                {"error": "Quantity must be at least 1"},
                status=status.HTTP_400_BAD_REQUEST
            )

        if quantity > cart_item.product.stock:
            return Response(
                {
                    "error": (
                        f"Only {cart_item.product.stock} items are available"
                    )
                },
                status=status.HTTP_400_BAD_REQUEST
            )

        cart_item.quantity = quantity
        cart_item.save(update_fields=["quantity"])

        cart.refresh_from_db()

        return Response(
            {
                "message": "Cart quantity updated",
                "cart": CartSerializer(cart).data
            },
            status=status.HTTP_200_OK
        )


class RemoveCartItemView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def delete(self, request, pk):
        cart = get_object_or_404(
            Cart,
            user=request.user
        )

        cart_item = get_object_or_404(
            CartItem,
            id=pk,
            cart=cart
        )

        cart_item.delete()

        cart.refresh_from_db()

        return Response(
            {
                "message": "Product removed from cart",
                "cart": CartSerializer(cart).data
            },
            status=status.HTTP_200_OK
        )


class ClearCartView(APIView):
    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def delete(self, request):
        cart, created = Cart.objects.get_or_create(
            user=request.user
        )

        cart.items.all().delete()

        return Response(
            {"message": "Cart cleared successfully"},
            status=status.HTTP_200_OK
        )
