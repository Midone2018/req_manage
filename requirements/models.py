import uuid

from django.core.validators import MinLengthValidator
from django.core.exceptions import ValidationError
from django.db import models


class Requirements(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "草稿"
        PENDING_REVIEW = "pending_review", "待评审"
        REVIEWED = "reviewed", "已审批"
        IN_PROGRESS = "in_progress", "开发中"
        COMPLETED = "completed", "已完成"
        CLOSED = "closed", "已关闭"

    class Priority(models.TextChoices):
        P0 = "P0", "P0 紧急"
        P1 = "P1", "P1 高"
        P2 = "P2", "P2 中"
        P3 = "P3", "P3 低"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    serial_no = models.CharField(max_length=20, unique=True)
    title = models.CharField(max_length=200, validators=[MinLengthValidator(2)])
    description = models.TextField()
    type = models.CharField(
        max_length=10,
        choices=[("rd", "研发需求"), ("user", "用户需求"), ("business", "业务需求")],
    )
    priority = models.CharField(
        max_length=2, choices=Priority.choices, default=Priority.P2
    )
    status = models.CharField(
        max_length=20, choices=Status.choices, default=Status.DRAFT
    )
    product = models.ForeignKey(
        "products.Product",
        on_delete=models.PROTECT,
        verbose_name="所属产品",
        help_text="需求直接归属与产品",
    )
    module = models.ForeignKey(
        "products.ProductModule",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="module_requirements",
        verbose_name="所属模块",
        help_text="可选，必须属于同一产品",
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="children",
        verbose_name="父需求",
    )
    created_by = models.ForeignKey(
        "accounts.User", on_delete=models.PROTECT, related_name="created_requirements"
    )
    assigned_to = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_requirements",
    )
    close_reason = models.CharField(max_length=20, blank=True)
    close_note = models.TextField(blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def clean(self):
        super().clean()

        if self.product_id and self.module_id:
            if self.module.product_id != self.product_id:
                raise ValidationError({"module": "模块必须属于同一产品"})

        if self.parent_id:
            if self.parent.product_id != self.product_id:
                raise ValidationError({"parent": "父需求必须属于同一产品"})

            if self.parent_id == self.pk:
                raise ValidationError({"parent": "需求不能将自己作为父需求"})

            depth = 1
            parent = self.parent

            while parent:
                depth += 1
                parent = parent.parent

            if depth > 3:
                raise ValidationError({"parent": "模块最多支持三级嵌套"})

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    class Meta:
        db_table = "requirements"

        indexes = [
            models.Index(
                fields=["product", "status"],
                name="idx_req_product_status",
                condition=models.Q(deleted_at__isnull=True),
            ),
            models.Index(
                fields=["assigned_to"],
                name="idx_req_assigned",
                condition=models.Q(deleted_at__isnull=True),
            ),
            models.Index(fields=["parent"], name="idx_product_parent"),
        ]
