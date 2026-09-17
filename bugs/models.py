import uuid

from django.db import models

# Create your models here.


class Bugs(models.Model):
    """Bugs"""

    class BugSeverity(models.TextChoices):
        CRITICAL = "critical", "致命"
        MAJOR = "major", "严重"
        MINOR = "minor", "一般"
        TRIVIAL = "trivial", "轻微"
        SUGGESTION = "suggestion", "建议"

    class BugStatus(models.TextChoices):
        NEW = "new", "新建"
        CONFIRMED = "confirmed", "已确认"
        ASSIGNED = "assigned", "已分配"
        INPROGRESS = "in_progress", "修复中"
        FIXED = "fixed", "已修复"
        VERIFIED = "verified", "已验证"
        CLOSED = "closed", "已关闭"

    class BugResolution(models.TextChoices):
        FIXED = "fixed", "已修复"
        DUPLICATE = "duplicate", "重复"
        WONTFIX = "wontfix", "不予修复"
        CANNOT_REPRODUCE = "cannot_reproduce", "无法复现"

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    serial_no = models.CharField("序列号", max_length=20, unique=True)
    title = models.CharField("标题", max_length=200)
    description = models.TextField("描述", blank=True)
    severity = models.CharField("严重程度", choices=BugSeverity.choices)
    status = models.CharField("状态", choices=BugStatus.choices)
    product = models.ForeignKey(
        "product.Product",
        on_delete=models.CASCADE,
        verbose_name="项目编号",
        related_name="product",
    )
    module = models.ForeignKey(
        "product.ProductModule",
        on_delete=models.SET_NULL,
        verbose_name="产品模型编号",
        related_name="module",
    )
    found_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        verbose_name="发现人",
        related_name="found_bugs",
        db_column="found_by",
    )
    assigned_to = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        verbose_name="指派人",
        related_name="assigned_bugs",
        db_column="assigned_to",
    )
    resolution = models.CharField("解决方案", choices=BugResolution.choices)
    resolution_note = models.TextField("备注", blank=True)
    resolved_at = models.DateTimeField("解决时间")
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "bugs"
        verbose_name = "BUG"
        verbose_name_plural = "BUG"

        indexes = [
            models.Index(
                fields=["product", "-severity"],
                condition=~models.Q(status__in=["verified", "closed"]),
                name="idx_bugs_product_severity",
            ),
            models.Index(
                fields=["assigned_to"],
                condition=~models.Q(
                    status__in=["verified", "closed"]
                ),
                name="idx_bugs_assigned",
            ),
            models.Index(
                fields=["product", "status"],
                name="idx_bugs_product_status",
            ),
            models.Index(
                fields=["module"],
                name="idx_bugs_module",
            ),
        ]
