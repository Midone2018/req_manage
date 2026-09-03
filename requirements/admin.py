from django.contrib import admin

from .models import (
    PlanRequirements,
    Plans,
    ProductRequirementSequence,
    RequirementChanges,
    Requirements,
)


@admin.register(Requirements)
class RequirementsAdmin(admin.ModelAdmin):
    list_display = [
        "serial_no",
        "title",
        "type",
        "priority",
        "status",
        "product",
        "module",
        "assigned_to",
        "created_at",
    ]
    list_filter = ["type", "priority", "status", "source"]
    search_fields = ["serial_no", "title"]
    autocomplete_fields = ["product", "module", "assigned_to", "parent"]


@admin.register(ProductRequirementSequence)
class ProductRequirementSequenceAdmin(admin.ModelAdmin):
    list_display = ["product", "next_number"]
    autocomplete_fields = ["product"]


@admin.register(RequirementChanges)
class RequirementChangesAdmin(admin.ModelAdmin):
    list_display = ["requirement", "field_name", "old_value", "new_value", "changed_by", "created_at"]
    list_filter = ["field_name"]
    search_fields = ["requirement__serial_no"]
    autocomplete_fields = ["requirement", "changed_by"]


@admin.register(Plans)
class PlansAdmin(admin.ModelAdmin):
    list_display = ["title", "product", "start_date", "end_date", "created_by", "created_at"]
    list_filter = ["start_date", "end_date"]
    search_fields = ["title"]
    autocomplete_fields = ["product", "created_by"]


@admin.register(PlanRequirements)
class PlanRequirementsAdmin(admin.ModelAdmin):
    list_display = ["plan", "requirement", "created_at"]
    autocomplete_fields = ["plan", "requirement"]
