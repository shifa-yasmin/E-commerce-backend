from django.db import models

# Create your models here.
import uuid
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone

from products.models import Product

def generate_order_number():
    return f"CAN-{uuid.uuid4.hex[:12].upper()}"

class Oder(models.Model):

     STATUS_CHOICES = [
        ("pending", "Pending"),
        ("confirmed", "Confirmed"),
        ("shipped", "Shipped"),
        ("delivered", "Delivered"),
        ("cancelled", "Cancelled"),
    ]

