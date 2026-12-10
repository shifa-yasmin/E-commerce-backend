
import uuid

from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

from products.models import Product


# Generate a unique Canila order number
def generate_order_number():
    return f"CAN-{uuid.uuid4().hex[:12].upper()}"


class Order(models.Model):

    # Order status choices
    STATUS_CHOICES = [
        ("pending", "Pending"),
        ("confirmed", "Confirmed"),
        ("shipped", "Shipped"),
        ("delivered", "Delivered"),
        ("cancelled", "Cancelled"),
    ]

    # Payment status choices
    PAYMENT_STATUS_CHOICES = [
        ("pending", "Pending"),
        ("paid", "Paid"),
        ("failed", "Failed"),
        ("refunded", "Refunded"),
    ]

    # Customer who placed the order
    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="orders"
    )

    # Unique order number
    order_number = models.CharField(
        max_length=30,
        unique=True,
        default=generate_order_number,
        editable=False
    )

    # Total order amount
    total_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=0
    )

    # Order status
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default="pending"
    )

    # Payment status
    payment_status = models.CharField(
        max_length=20,
        choices=PAYMENT_STATUS_CHOICES,
        default="pending"
    )

    # Customer shipping address
    shipping_address = models.TextField()

    # Order creation date
    created_at = models.DateTimeField(
        default=timezone.now
    )

    # Razorpay order ID
    razorpay_order_id = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    # Razorpay payment ID
    razorpay_payment_id = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    def __str__(self):
        return f"{self.order_number} - {self.user.username}"


class OrderItem(models.Model):

    # Connect product items to an order
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="items"
    )

    # Ordered product
    product = models.ForeignKey(
        Product,
        on_delete=models.PROTECT,
        related_name="order_items"
    )

    # Product quantity
    quantity = models.PositiveIntegerField()

    # Product price at the time of ordering
    price = models.DecimalField(
        max_digits=10,
        decimal_places=2
    )

    def __str__(self):
        return f"{self.product.name} x {self.quantity}"

    # Calculate item subtotal
    @property
    def subtotal(self):
        return self.price * self.quantity


















# import uuid

# from django.db import models
# from django.contrib.auth.models import User
# from django.utils import timezone

# from products.models import Product


# # Generate a unique order number
# def generate_order_number():
#     return f"CAN-{uuid.uuid4().hex[:12].upper()}"


# class Order(models.Model):

#     STATUS_CHOICES = [
#         ("pending", "Pending"),
#         ("confirmed", "Confirmed"),
#         ("shipped", "Shipped"),
#         ("delivered", "Delivered"),
#         ("cancelled", "Cancelled"),
#     ]

#     PAYMENT_STATUS_CHOICES = [
#         ("pending", "Pending"),
#         ("paid", "Paid"),
#         ("failed", "Failed"),
#         ("refunded", "Refunded"),
#     ]

#     user = models.ForeignKey(
#         User,
#         on_delete=models.CASCADE,
#         related_name="orders"
#     )

#     order_number = models.CharField(
#         max_length=30,
#         unique=True,
#         default=generate_order_number,
#         editable=False
#     )

#     total_amount = models.DecimalField(
#         max_digits=10,
#         decimal_places=2,
#         default=0
#     )

#     status = models.CharField(
#         max_length=20,
#         choices=STATUS_CHOICES,
#         default="pending"
#     )

#     payment_status = models.CharField(
#         max_length=20,
#         choices=PAYMENT_STATUS_CHOICES,
#         default="pending"
#     )

#     shipping_address = models.TextField()

#     created_at = models.DateTimeField(
#         default=timezone.now
#     )

#     def __str__(self):
#         return f"{self.order_number} - {self.user.username}"


# class OrderItem(models.Model):

#     order = models.ForeignKey(
#         Order,
#         on_delete=models.CASCADE,
#         related_name="items"
#     )

#     product = models.ForeignKey(
#         Product,
#         on_delete=models.PROTECT,
#         related_name="order_items"
#     )

#     quantity = models.PositiveIntegerField()

#     price = models.DecimalField(
#         max_digits=10,
#         decimal_places=2
#     )

#     def __str__(self):
#         return f"{self.product.name} x {self.quantity}"

#     @property
#     def subtotal(self):
#         return self.price * self.quantity
