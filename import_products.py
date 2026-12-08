import os
import json
import shutil
import django

from pathlib import Path

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()

from django.conf import settings
from products.models import Category, Product


# Locate frontend db.json
PROJECT_DIR = Path(settings.BASE_DIR).parent

JSON_FILE = PROJECT_DIR / "frontend" / "db.json"
FRONTEND_IMAGES = PROJECT_DIR / "frontend" / "public"

# Read JSON file
with open(JSON_FILE, "r", encoding="utf-8") as file:
    data = json.load(file)

products_data = data["products"]

# Create media directory
MEDIA_PRODUCTS = Path(settings.MEDIA_ROOT) / "products"
MEDIA_PRODUCTS.mkdir(parents=True, exist_ok=True)

for item in products_data:

    # Create or get category
    category, created = Category.objects.get_or_create(
        name=item["category"]
    )

    # Copy product image from frontend/public to backend/media
    image_name = Path(item.get("image", "")).name
    image_path = ""

    if image_name:
        source_image = FRONTEND_IMAGES / image_name

        if source_image.exists():
            destination_image = MEDIA_PRODUCTS / image_name
            shutil.copy2(source_image, destination_image)
            image_path = f"products/{image_name}"
        else:
            print(f"Image not found: {source_image}")

    # Create or update product
    product, created = Product.objects.update_or_create(
        name=item["name"],
        defaults={
            "category": category,
            "description": "",
            "price": item["price"],
            "ingredients": item.get("ingredients", []),
            "image": image_path,
            "stock": 50,
            "is_available": True,
        }
    )

    print(
        f"{'Created' if created else 'Updated'}: {product.name}"
    )

print("\nProduct import completed!")
print("Categories:", Category.objects.count())
print("Products:", Product.objects.count())