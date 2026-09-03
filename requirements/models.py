import uuid
from django.conf import settings

from django.core.validators import MaxLengthValidator, MinLengthValidator
from django.core.exceptions import ValidationError
from django.db import models, transaction


class Requirements(models.Model):
    class RequirementType(models.TextChoices):
        RD = "rd", "研发需求"
        USER = "user", "用户需求"
        BUSINESS = "business", "业务需求"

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

    class Source(models.TextChoices):
        CUSTOMER = "customer", "客户"
        INTERNAL = "internal", "内部"
        PRODUCT = "product", "产品"
        OPERATION = "operation", "运营"
        OTHER = "other", "其他"

    class CloseReason(models.TextChoices):
        IMPLEMENTED = "implemented", "已实现"
        DUPLICATE = "duplicate", "重复"
        DEFERRED = "deferred", "延期"
        ABANDONED = "abandoned", "放弃"
        MERGED = "merged", "合并"

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    serial_no = models.CharField(
        "需求编号",
        max_length=32,
        unique=True,
        editable=False,
    )
    title = models.CharField(
        "标题",
        max_length=200,
        validators=[MinLengthValidator(2)],
    )
    source = models.CharField(
        "来源",
        choices=Source.choices, max_length=20, default=Source.INTERNAL, blank=True
    )
    close_reason = models.CharField(
        "关闭原因",
        choices=CloseReason.choices, max_length=20, blank=True
    )
    close_note = models.TextField("关闭说明", blank=True)
    description = models.TextField("描述", validators=[MaxLengthValidator(10000)])
    type = models.CharField(
        "需求类型",
        max_length=10,
        choices=RequirementType.choices,
    )
    priority = models.CharField("优先级", max_length=2, choices=Priority.choices)
    status = models.CharField(
        "状态",
        max_length=20, choices=Status.choices, default=Status.DRAFT
    )
    product = models.ForeignKey(
        "products.Product",
        on_delete=models.CASCADE,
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
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="created_requirements",
        verbose_name="创建人",
    )
    assigned_to = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_requirements",
        verbose_name="负责人",
    )
    deleted_at = models.DateTimeField("删除时间", null=True, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    def clean(self):
        super().clean()

        # 标题在产品内唯一（应用层校验，软删除的需求不计入）
        if self.title and self.product_id:
            qs = Requirements.objects.filter(
                product_id=self.product_id,
                title=self.title,
                deleted_at__isnull=True,
            )
            if self.pk:
                qs = qs.exclude(pk=self.pk)
            if qs.exists():
                raise ValidationError({"title": "该产品下已存在同名需求"})

        if self.status == self.Status.CLOSED and not self.close_reason:
            raise ValidationError({"close_reason": "关闭的需求必须提供关闭原因"})

        if self.product_id and self.module_id:
            if self.module.product_id != self.product_id:
                raise ValidationError({"module": "需求必须属于同一产品"})

        if self.parent_id:
            if self.parent.product_id != self.product_id:
                raise ValidationError({"parent": "父需求必须属于同一产品"})

            if self.parent_id == self.pk:
                raise ValidationError({"parent": "需求不能将自己作为父需求"})

            # 防环：沿 parent 向上走，若回到自己则说明形成了环
            visited = set()
            ancestor = self.parent
            while ancestor:
                if ancestor.pk in visited:
                    raise ValidationError({"parent": "需求层级中已存在循环"})
                visited.add(ancestor.pk)

                if ancestor.pk == self.pk:
                    raise ValidationError(
                        {"parent": "不能将自身或其子孙需求设为父需求"}
                    )
                ancestor = ancestor.parent

            # 层级校验：本需求所在层级 = 父链长度 + 1，不得超过配置上限
            max_depth = settings.REQUIREMENT_MAX_DEPTH
            depth = 1
            node = self.parent
            while node:
                depth += 1
                node = node.parent
            if depth > max_depth:
                raise ValidationError(
                    {
                        "parent": (
                            f"超出系统设置的层级范围（最多 {max_depth} 级），无法保存"
                        )
                    }
                )

    # 需求编号为产品内自增，在 save 时生成
    def save(self, *args, **kwargs):
        if self._state.adding:
            if self.serial_no:
                raise ValidationError(
                    {"serial_no": "需求编号由系统自动生成，不能手动设置"}
                )

            self.full_clean(exclude=["serial_no"])
            with transaction.atomic():
                self._generate_serial_no()
                self.full_clean()
                super().save(*args, **kwargs)
            return

        self.full_clean()
        super().save(*args, **kwargs)

    def _generate_serial_no(self):
        from products.models import Product

        product = Product.objects.select_for_update().get(pk=self.product_id)
        sequence, _ = ProductRequirementSequence.objects.get_or_create(
            product_id=product.pk,
            defaults={"next_number": 1000},
        )
        sequence = ProductRequirementSequence.objects.select_for_update().get(
            pk=sequence.pk
        )
        number = sequence.next_number
        sequence.next_number = number + 1
        sequence.save(update_fields=["next_number"])
        self.serial_no = f"{product.code}-{number}"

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
                condition=models.Q(
                    deleted_at__isnull=True,
                    status__in=[
                        "draft",
                        "pending_review",
                        "reviewed",
                        "in_progress",
                    ],
                ),
            ),
            models.Index(
                fields=["module"],
                name="idx_requirements_module",
                condition=models.Q(deleted_at__isnull=True),
            ),
            models.Index(
                fields=["parent"],
                name="idx_requirements_parent",
                condition=models.Q(parent__isnull=False),
            ),
            models.Index(
                fields=["product", "-created_at"],
                name="idx_req_product_created",
                condition=models.Q(deleted_at__isnull=True),
            ),
            models.Index(
                fields=["product", "type"],
                name="idx_requirements_type",
                condition=models.Q(deleted_at__isnull=True),
            ),
        ]


class ProductRequirementSequence(models.Model):
    product = models.OneToOneField(
        "products.Product",
        on_delete=models.CASCADE,
        related_name="requirement_sequence",
        verbose_name="产品",
    )
    next_number = models.PositiveIntegerField("下一个编号", default=1000)

    class Meta:
        db_table = "product_requirement_sequences"
        verbose_name = "产品需求编号序列"
        verbose_name_plural = "产品需求编号序列"

    def __str__(self):
        return (
            f"ProductRequirementSequence(product={self.product.code}, "
            f"next_number={self.next_number})"
        )


class RequirementChanges(models.Model):
    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    requirement = models.ForeignKey(
        "Requirements", on_delete=models.CASCADE, verbose_name="需求"
    )
    changed_by = models.ForeignKey(
        "accounts.User",
        db_column="changed_by",
        on_delete=models.PROTECT,
        verbose_name="变更人",
    )
    field_name = models.CharField("字段名称", max_length=50)
    old_value = models.TextField("旧值", blank=True)
    new_value = models.TextField("新值", blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "requirement_changes"
        verbose_name = "需求变更"
        verbose_name_plural = "需求变更"

        indexes = [
            models.Index(
                fields=["requirement", "-created_at"],
                name="idx_req_changes_requirement",
            )
        ]

    def __str__(self):
        serial = self.requirement.serial_no if self.requirement_id else "N/A"
        return f"RequirementChanges({serial}, {self.field_name}, {self.old_value} -> {self.new_value})"


class Plans(models.Model):
    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(
        "products.Product", on_delete=models.CASCADE, verbose_name="产品"
    )
    title = models.CharField("标题", max_length=50, validators=[MinLengthValidator(2)])
    start_date = models.DateField("开始日期")
    end_date = models.DateField("结束日期")
    description = models.TextField("描述", blank=True, max_length=2000)
    created_by = models.ForeignKey(
        "accounts.User", on_delete=models.PROTECT, verbose_name="创建人"
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "plans"
        verbose_name = "计划"
        verbose_name_plural = "计划"

        constraints = [
            models.UniqueConstraint(
                fields=["product", "title"],
                name="uq_plans_product_title",
            ),
            models.CheckConstraint(
                condition=models.Q(end_date__gt=models.F("start_date")),
                name="ck_plan_dates",
            ),
        ]

        indexes = [models.Index(fields=["product"], name="idx_plans_product")]

    def __str__(self):
        return f"Plans({self.product.code}, {self.title}, {self.start_date} -> {self.end_date})"


class PlanRequirements(models.Model):
    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    plan = models.ForeignKey("Plans", on_delete=models.CASCADE, verbose_name="计划")
    requirement = models.ForeignKey(
        "Requirements", on_delete=models.CASCADE, verbose_name="需求"
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "plan_requirements"
        verbose_name = "计划需求关联"
        verbose_name_plural = "计划需求关联"

        constraints = [
            models.UniqueConstraint(
                fields=["plan", "requirement"],
                name="uq_plan_requirements",
            )
        ]

        indexes = [
            models.Index(fields=["requirement"], name="idx_plan_req_requirement")
        ]