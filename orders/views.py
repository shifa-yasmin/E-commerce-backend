
import logging
from decimal import Decimal

from django.conf import settings
from django.db import transaction

from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework_simplejwt.authentication import JWTAuthentication

from cart.models import Cart, CartItem
from products.models import Product
from .models import Order, OrderItem
from .serializers import OrderSerializer


logger = logging.getLogger(__name__)


class OrderCreateView(APIView):

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def post(self, request):

        shipping_address = request.data.get("shipping_address", "")

        if not isinstance(shipping_address, str) or not shipping_address.strip():
            return Response(
                {"error": "Shipping address is required."},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:

            with transaction.atomic():

                # 1. Get user's cart
                cart = (
                    Cart.objects
                    .select_for_update()
                    .filter(user=request.user)
                    .first()
                )

                if cart is None:
                    return Response(
                        {"error": "Cart not found. Please add products."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                # 2. Get cart items
                cart_items = list(
                    CartItem.objects
                    .filter(cart=cart)
                    .select_related("product")
                    .order_by("id")
                )

                if not cart_items:
                    return Response(
                        {"error": "Your cart is empty."},
                        status=status.HTTP_400_BAD_REQUEST
                    )

                # 3. Lock products
                product_ids = [item.product_id for item in cart_items]

                locked_products = {
                    product.id: product
                    for product in Product.objects
                    .select_for_update()
                    .filter(id__in=product_ids)
                }

                total_amount = Decimal("0.00")
                order_items_data = []

                # 4. Validate products and calculate total
                for item in cart_items:

                    product = locked_products.get(item.product_id)

                    if product is None:
                        return Response(
                            {"error": "A product no longer exists."},
                            status=status.HTTP_400_BAD_REQUEST
                        )

                    if not product.is_available:
                        return Response(
                            {"error": f"{product.name} is unavailable."},
                            status=status.HTTP_400_BAD_REQUEST
                        )

                    if item.quantity <= 0:
                        return Response(
                            {"error": f"Invalid quantity for {product.name}."},
                            status=status.HTTP_400_BAD_REQUEST
                        )

                    if item.quantity > product.stock:
                        return Response(
                            {
                                "error": (
                                    f"Only {product.stock} units of "
                                    f"{product.name} are available."
                                )
                            },
                            status=status.HTTP_400_BAD_REQUEST
                        )

                    price = product.price
                    subtotal = price * item.quantity

                    total_amount += subtotal

                    order_items_data.append({
                        "product": product,
                        "quantity": item.quantity,
                        "price": price,
                    })

                # 5. Create order
                order = Order.objects.create(
                    user=request.user,
                    total_amount=total_amount,
                    shipping_address=shipping_address.strip(),
                    status="pending",
                    payment_status="pending",
                )

                # 6. Create order items and update stock
                for item_data in order_items_data:

                    product = item_data["product"]
                    quantity = item_data["quantity"]

                    OrderItem.objects.create(
                        order=order,
                        product=product,
                        quantity=quantity,
                        price=item_data["price"],
                    )

                    product.stock -= quantity
                    product.save(update_fields=["stock"])

                # 7. Clear cart
                CartItem.objects.filter(cart=cart).delete()

                # 8. Serialize order
                serializer = OrderSerializer(
                    order,
                    context={"request": request}
                )

                order_data = serializer.data

            return Response(
                {
                    "message": "Order placed successfully.",
                    "order": order_data,
                },
                status=status.HTTP_201_CREATED
            )

        except Exception as error:

            logger.exception(
                "Order creation failed for user %s",
                request.user.id
            )

            error_message = (
                str(error) if settings.DEBUG
                else "Unable to place order. Please try again."
            )

            return Response(
                {"error": error_message},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class OrderHistoryView(APIView):

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request):

        orders = (
            Order.objects
            .filter(user=request.user)
            .prefetch_related("items__product")
            .order_by("-created_at")
        )

        serializer = OrderSerializer(
            orders,
            many=True,
            context={"request": request}
        )

        return Response(serializer.data)


class OrderDetailView(APIView):

    authentication_classes = [JWTAuthentication]
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):

        order = (
            Order.objects
            .filter(pk=pk, user=request.user)
            .prefetch_related("items__product")
            .first()
        )

        if order is None:
            return Response(
                {"error": "Order not found."},
                status=status.HTTP_404_NOT_FOUND
            )

        serializer = OrderSerializer(
            order,
            context={"request": request}
        )

        return Response(serializer.data)
