import uuid

from django.core.validators import MinLengthValidator
from django.db import models
from django.core.exceptions import ValidationError


class ProductLine(models.Model):
    """产品线"""

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField("产品线名称", max_length=30, unique=True)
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

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField("产品编码", max_length=10, unique=True)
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

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name="product_members",
        verbose_name="产品",
    )
    user = models.ForeignKey(
        "accounts.User",
        on_delete=models.CASCADE,
        related_name="product_memberships",
        verbose_name="成员",
    )
    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_product_members",
        verbose_name="创建人",
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    role = models.ForeignKey(
        "accounts.Role",
        on_delete=models.RESTRICT,
        verbose_name="角色",
    )

    class Meta:
        db_table = "product_members"
        verbose_name = "产品成员"
        verbose_name_plural = "产品成员"
        constraints = [
            models.UniqueConstraint(
                fields=["product", "user"],
                name="unique_product_member",
            )
        ]

        indexes = [
            models.Index(fields=["user"], name="idx_product_members_user"),
            models.Index(fields=["product"], name="idx_product_members_product"),
            models.Index(fields=["role"], name="idx_product_members_role"),
        ]


class ProductModule(models.Model):
    """产品模块(树形结构)"""

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)

    product = models.ForeignKey(
        "products.Product",
        on_delete=models.CASCADE,
        related_name="modules",
        verbose_name="所属产品",
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="submodules",
        verbose_name="父模块",
    )
    name = models.CharField(max_length=20, verbose_name="模块名称")

    owner = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="owned_modules",
        verbose_name="负责人",
    )

    sort_order = models.IntegerField(
        default=0, verbose_name="排序", help_text="越小越靠前"
    )
    is_default = models.BooleanField(default=False, verbose_name="是否默认模块")
    deleted_at = models.DateTimeField(null=True, blank=True, verbose_name="删除时间")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="创建时间")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="更新时间")

    class Meta:
        db_table = "product_modules"
        verbose_name = "产品模块"
        verbose_name_plural = "产品模块"

        constraints = [
            models.UniqueConstraint(
                fields=["product", "parent", "name"],
                name="uq_product_modules_sibling",
            ),
        ]

        indexes = [
            models.Index(
                fields=["product"],
                condition=models.Q(deleted_at__isnull=True),
                name="idx_product_modules_product",
            ),
            models.Index(
                fields=["parent"],
                condition=models.Q(deleted_at__isnull=True),
                name="idx_product_modules_parent",
            ),
        ]

    def clean(self):
        super().clean()

        if self.parent_id is not None and self.parent_id == self.pk:
            raise ValidationError({"parent": "不能将自己设为父模块"})

        if self.parent_id:
            if self.parent.product_id != self.product_id:
                raise ValidationError({"parent": "父模块必须属于同一产品"})

            visited = set()
            current = self.parent
            while current:
                if current.pk in visited:
                    raise ValidationError({"parent": "模块层级中已存在循环"})
                visited.add(current.pk)

                current = current.parent

    def save(self, *args, **kwargs):
        self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

# class Version(models.Model):
#     """版本"""
#     id = models.UUIDField()