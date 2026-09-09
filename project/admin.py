from django.contrib import admin
from django.utils import timezone

from project.models import Project

# Register your models here.
@admin.register(Project)
class ProjectAdmin(admin.ModelAdmin):
    
    def get_queryset(self, request):
        """admin 列表只展示未删除的"""
        qs = super().get_queryset(request)
        return qs.filter(deleted_at__isnull=True)

    def has_delete_permission(self, request, obj = None):
        """#禁用删除按钮针对列表页的删除操作）"""
        if obj and obj.status == Project.ProjectStatus.IN_PROGRESS:
            return False
        return super().has_delete_permission(request, obj)

    def delete_model(self, request, obj):
        """把删除改成软删除（置 deleted_at）"""
        obj.deleted_at = timezone.now()
        obj.save(update_fields=["deleted_at"])

    def delete_queryset(self, request, queryset):
        """批量删除也走软删除"""
        queryset.update(delete_at = timezone.now())