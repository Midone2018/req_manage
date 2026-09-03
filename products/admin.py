from django.contrib import admin

from .models import Product, ProductLine, ProductMembers, ProductModule


@admin.register(ProductLine)
class ProductLineAdmin(admin.ModelAdmin):
    list_display = ["name", "sort_order", "created_at", "deleted_at"]
    search_fields = ["name"]
    ordering = ["sort_order", "created_at"]


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["code", "name", "product_line", "owner", "created_at"]
    list_filter = ["product_line", "deleted_at"]
    search_fields = ["code", "name"]
    autocomplete_fields = ["product_line", "owner"]


@admin.register(ProductMembers)
class ProductMembersAdmin(admin.ModelAdmin):
    list_display = ["product", "user", "role", "created_by", "created_at"]
    autocomplete_fields = ["product", "user", "created_by", "role"]


@admin.register(ProductModule)
class ProductModuleAdmin(admin.ModelAdmin):
    list_display = ["id", "product", "name"]
    search_fields = ["name"]
    autocomplete_fields = ["product"]
