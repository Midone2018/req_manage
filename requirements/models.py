import uuid

from django.core.validators import MinLengthValidator
from django.core.exceptions import ValidationError
from django.db import models


class Requirements(models.Model):
    # 需求父子层级上限（对齐禅道：系统可配置，默认 3 级）
    MAX_DEPTH = 3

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
                raise ValidationError({"module": "需求必须属于同一产品"})

        if self.parent_id:
            if self.parent.product_id != self.product_id:
                raise ValidationError({"parent": "父需求必须属于同一产品"})

            if self.parent_id == self.pk:
                raise ValidationError({"parent": "需求不能将自己作为父需求"})

            # 防环：沿 parent 向上走，若回到自己则说明形成了环
            ancestor = self.parent
            while ancestor:
                if ancestor.pk == self.pk:
                    raise ValidationError(
                        {"parent": "不能将自身或其子孙需求设为父需求"}
                    )
                ancestor = ancestor.parent

            # 层级校验：本需求所在层级 = 父链长度 + 1，不得超过 MAX_DEPTH
            depth = 1
            node = self.parent
            while node:
                depth += 1
                node = node.parent
            if depth > self.MAX_DEPTH:
                raise ValidationError(
                    {
                        "parent": (
                            f"超出系统设置的层级范围（最多 {self.MAX_DEPTH} 级），无法保存"
                        )
                    }
                )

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
