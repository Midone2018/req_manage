import uuid

from django.core.validators import MinLengthValidator
from django.db import models
from itertools import product


class ProductLine(models.Model):
    """产品线"""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField("名称", max_length=30, unique=True)
    sort_order = models.IntegerField("排序", default=0, help_text="越小越靠前")
    deleted_at = models.DateTimeField("删除时间", null=True, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "product_lines"
        verbose_name = "产品线"
        verbose_name_plural = "产品线"
        ordering = ["sort_order", "created_at"]

    def __str__(self):
        return self.name


class Product(models.Model):
    """产品"""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField("产品标识", max_length=10, unique=True)
    name = models.CharField(
        "产品名称", max_length=50, unique=True, validators=[MinLengthValidator(2)]
    )
    description = models.TextField("描述", blank=True)
    product_line = models.ForeignKey(
        ProductLine,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="products",
        verbose_name="所属产品线",
    )
    owner = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="owned_products",
        verbose_name="负责人",
    )
    deleted_at = models.DateTimeField("删除时间", null=True, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "products"
        verbose_name = "产品"
        verbose_name_plural = "产品"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(code__regex=r"^[A-Z0-9]{2,10}$"),
                name="ck_products_code_format",
            ),
        ]

        indexes = [
            # 按产品线查询产品（只查未删除的）
            models.Index(
                fields=["product_line"],
                name="idx_products_product_line",
                condition=models.Q(deleted_at__isnull=True),
            ),
            # 按负责人查询产品（只查未删除的）
            models.Index(
                fields=["owner"],
                name="idx_products_owner",
                condition=models.Q(owner__isnull=False, deleted_at__isnull=True),
            ),
        ]

    def __str__(self):
        return f"{self.code} - {self.name}"


class ProductMembers(models.Model):
    """产品成员"""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    product_id = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="product_members",
        verbose_name="产品ID",
    )
    owner = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="owner_members",
        verbose_name="成员用户名",
    )


class ProductModule(models.Model):
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="modules",
        verbose_name="所属产品",
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="submodules",
        verbose_name="子模块",
    )
    name = models.CharField(max_length=50, verbose_name="模块名称")
