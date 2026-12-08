from django.shortcuts import render

# Create your views here.
from django.db.models import Q
from rest_framework.generics import ListAPIView,RetrieveAPIView
from .models import Product,Category
from .serializers import ProductSerializer,CategorySerializer

class ProductListView(ListAPIView):
    serializer_class=ProductSerializer

    def get_queryset(self):
        self.queryset=Product.objects.select_related("category").filter(is_available=True)
        search=self.request.query_params.get("search")

        if search:
            self.queryset=self.queryset.filter(Q(name__icontains=search) | Q(description__icontains=search))
        category=self.request.query_params.get("category")
        if category:
            queryset = queryset.filter(
                category__name__iexact=category
            )
        return queryset

class ProductDetailView(RetrieveAPIView):
    queryset=Product.objects.select_related("category")
    serializer_class=ProductSerializer
class CategoryListView(ListAPIView):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer

    
    