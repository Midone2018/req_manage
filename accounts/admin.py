from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import (
    Permission,
    Role,
    RolePermission,
    UserGlobalRoles,
    User,
)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """自定义用户管理（适配自定义 User 模型）"""

    ordering = ["username"]
    list_display = [
        "username",
        "full_name",
        "email",
        "is_active",
        "is_staff",
        "created_at",
    ]
    list_filter = ["is_active", "is_staff", "is_superuser"]
    search_fields = ["username", "full_name", "email"]

    fieldsets = (
        (None, {"fields": ("username", "password")}),
        ("个人信息", {"fields": ("full_name", "email", "avatar_url")}),
        (
            "权限",
            {
                "fields": (
                    "is_active",
                    "is_staff",
                    "is_superuser",
                    "groups",
                    "user_permissions",
                )
            },
        ),
        ("重要时间", {"fields": ("last_login", "created_at", "updated_at")}),
    )
    readonly_fields = ["created_at", "updated_at"]
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("username", "email", "full_name", "password1", "password2"),
            },
        ),
    )


class RolePermissionInline(admin.TabularInline):
    """角色-权限关联内联（因 RolePermission 为自定义中间表，用 inline 管理）"""

    model = RolePermission
    extra = 0


@admin.register(Role)
class RoleAdmin(admin.ModelAdmin):
    list_display = ["code", "name", "scope", "is_active", "is_system", "created_at"]
    list_filter = ["scope", "is_active", "is_system"]
    search_fields = ["code", "name"]
    inlines = [RolePermissionInline]


@admin.register(Permission)
class PermissionAdmin(admin.ModelAdmin):
    list_display = ["code", "name", "module", "description"]
    list_filter = ["module"]
    search_fields = ["code", "name", "module"]


@admin.register(RolePermission)
class RolePermissionAdmin(admin.ModelAdmin):
    list_display = ["id", "role", "permission"]
    autocomplete_fields = ["role", "permission"]


@admin.register(UserGlobalRoles)
class UserGlobalRolesAdmin(admin.ModelAdmin):
    list_display = ["user", "role", "created_by", "created_at"]
    autocomplete_fields = ["user", "role", "created_by"]
