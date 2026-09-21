import uuid

from django.db import connection, models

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
    severity = models.CharField("严重程度", choices=BugSeverity.choices, max_length=20)
    status = models.CharField("状态", choices=BugStatus.choices, max_length=20,default=BugStatus.NEW)
    product = models.ForeignKey(
        "products.Product",
        on_delete=models.CASCADE,
        verbose_name="项目编号",
        related_name="product",
    )
    module = models.ForeignKey(
        "products.ProductModule",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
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
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="指派人",
        related_name="assigned_bugs",
        db_column="assigned_to",
    )
    resolution = models.CharField(
        "解决方案", choices=BugResolution.choices, null=True, blank=True
        , max_length=30
    )
    resolution_note = models.TextField("备注", blank=True)
    resolved_at = models.DateTimeField("解决时间", null=True, blank=True)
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
                condition=~models.Q(status__in=["verified", "closed"]),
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

    def save(self, *args, **kwargs):
        # 新增时才取号
        if not self.serial_no:
            with connection.cursor() as cursor:
                cursor.execute("SELECT nextval('seq_bug')")
                self.serial_no = str(cursor.fetchone()[0])
        super().save(*args, **kwargs)

    def __str__(self):
        """展示格式: BUG编号 | bug标题 | BUG状态 | 严重程度 | 发现人 | 指派人"""
        return (
            f"{self.serial_no} | "
            f"{self.title} | "
            f"{self.severity} | "
            f"{self.status} | "
            f"{self.found_by} | "
            f"{self.assigned_to} | "
        )


class BugAffectedVersions(models.Model):
    """影响版本"""

    bug = models.ForeignKey(
        "Bugs", on_delete=models.CASCADE, verbose_name="Bug编号", related_name="bugs"
    )
    version = models.ForeignKey(
        "products.Version",
        on_delete=models.CASCADE,
        verbose_name="bug版本",
        related_name="BugVersion",
    )

    pk = models.CompositePrimaryKey("bug", "version")

    class Meta:
        db_table = "bug_affected_versions"
        verbose_name = "影响版本"
        verbose_name_plural = "影响版本"

        indexes = [models.Index(fields=["version"], name="idx_bav_version")]

    def __str__(self):
        return f"{self.bug} | {self.version}"


class BugFixedVersions(models.Model):
    """修复版本"""

    bug = models.ForeignKey(
        "Bugs",
        on_delete=models.CASCADE,
        verbose_name="Bug编号",
        related_name="fixedBugs",
    )
    version = models.ForeignKey(
        "products.Version",
        on_delete=models.CASCADE,
        verbose_name="bug版本",
        related_name="fixedBugVersion",
    )

    pk = models.CompositePrimaryKey("bug", "version")

    class Meta:
        db_table = "bug_fixed_versions"
        verbose_name = "修复版本"
        verbose_name_plural = "修复版本"

        indexes = [models.Index(fields=["version"], name="idx_bfv_version")]

    def __str__(self):
            return f"{self.bug} | {self.version}"


class TestCase(models.Model):
    """测试用例"""

    class TestCaseResult(models.TextChoices):
        PASS = "pass", "通过"
        FAIL = "fail", "失败"
        BLOCKED = "blocked", "阻塞"
        SKIPPED = "skipped", "跳过"

    class TestCaseStepType(models.TextChoices):
        STEP = "step", "步骤"
        GROUP = "group", "分组"
        ITEM = "item", "组内步骤"

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    serial_no = models.CharField("用例编号", max_length=20, unique=True, editable=False)
    title = models.CharField("标题", max_length=200)
    precondition = models.TextField("前提条件", blank=True)
    product = models.ForeignKey(
        "products.Product",
        on_delete=models.CASCADE,
        verbose_name="所属产品",
        related_name="test_cases",
    )
    module = models.ForeignKey(
        "products.ProductModule",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="所属模块",
        related_name="module_test_cases",
    )
    requirement = models.ForeignKey(
        "requirements.Requirements",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="关联需求",
        related_name="test_cases",
    )
    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        verbose_name="创建人",
        related_name="created_test_cases",
    )
    last_result = models.CharField(
        "最后结果",
        choices=TestCaseResult.choices,
        max_length=10,
        null=True,
        blank=True,
    )
    deleted_at = models.DateTimeField("删除时间", null=True, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "test_cases"
        verbose_name = "测试用例"
        verbose_name_plural = "测试用例"

        indexes = [
            models.Index(
                fields=["product"],
                condition=models.Q(deleted_at__isnull=True),
                name="idx_tc_product",
            ),
            models.Index(
                fields=["requirement"],
                condition=models.Q(deleted_at__isnull=True),
                name="idx_tc_requirement",
            ),
        ]

    def save(self, *args, **kwargs):
        # 新增时才取号：TC-1001 格式（全局序列，禅道式）
        if not self.serial_no:
            with connection.cursor() as cursor:
                cursor.execute("SELECT nextval('seq_test_case')")
                self.serial_no = f"TC-{cursor.fetchone()[0]}"
        super().save(*args, **kwargs)

    def __str__(self):
        """展示格式: 用例编号 | 标题 | 最后结果"""
        return f"{self.serial_no} | {self.title} | {self.last_result or '未执行'}"


class TestCaseStep(models.Model):
    """测试用例步骤子表（对齐禅道 zt_casestep）"""

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        verbose_name="父步骤",
        related_name="children",
    )
    test_case = models.ForeignKey(
        "TestCase",
        on_delete=models.CASCADE,
        verbose_name="所属用例",
        related_name="steps",
    )
    version = models.IntegerField("版本", default=1)
    type = models.CharField(
        "步骤类型",
        choices=TestCase.TestCaseStepType.choices,
        max_length=10,
        default=TestCase.TestCaseStepType.STEP,
    )
    action = models.TextField("步骤描述")
    expect = models.TextField("预期结果", blank=True, default="")
    deleted_at = models.DateTimeField("删除时间", null=True, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "test_case_steps"
        verbose_name = "测试用例步骤"
        verbose_name_plural = "测试用例步骤"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(type__in=TestCase.TestCaseStepType.values),
                name="ck_tcs_type",
            ),
        ]

        indexes = [
            models.Index(
                fields=["test_case", "version"],
                name="idx_tcs_case",
            ),
            models.Index(
                fields=["parent"],
                name="idx_tcs_parent",
            ),
        ]

    def __str__(self):
        """展示格式: 步骤类型 | 步骤描述"""
        return f"{self.get_type_display()} | {self.action}" 