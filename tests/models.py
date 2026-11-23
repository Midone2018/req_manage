import uuid

from django.db import connection, models

# Create your models here.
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
    """测试用例步骤子表"""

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


class TestCaseVersions(models.Model):
    """测试用例关联发布版本"""

    test_case = models.ForeignKey(
        "TestCase",
        on_delete=models.CASCADE,
        verbose_name="测试用例",
        related_name="versions",
    )

    version = models.ForeignKey(
        "products.Version",
        on_delete=models.CASCADE,
        verbose_name="发布版本",
        related_name="test_cases",
    )

    pk = models.CompositePrimaryKey("test_case", "version")

    class Meta:
        db_table = "test_case_versions"
        verbose_name = "测试用例关联发布版本"
        verbose_name_plural = "测试用例关联发布版本"

    def __str__(self):
        """展示格式: 测试用例 | 发布版本"""
        return f"{self.test_case} | {self.version}"


class TestExecutions(models.Model):
    """测试执行记录"""

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    test_case = models.ForeignKey(
        "TestCase",
        on_delete=models.CASCADE,
        verbose_name="测试用例",
        related_name="executions",
    )
    executed_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        verbose_name="执行人",
        related_name="test_executions",
    )
    result = models.CharField(
        "执行结果",
        choices=TestCase.TestCaseResult.choices,
        max_length=10,
    )
    step_results = models.JSONField("步骤执行结果", default=list, blank=True)
    created_bug = models.ForeignKey(
        "bugs.Bugs",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="创建的BUG",
        related_name="created_by_execution",
    )
    executed_at = models.DateTimeField("执行时间", auto_now_add=True)

    class Meta:
        db_table = "test_executions"
        verbose_name = "测试执行记录"
        verbose_name_plural = "测试执行记录"

        indexes = [
            models.Index(
                fields=["test_case", "-executed_at"],
                name="idx_te_test_case",
            ),
            models.Index(
                fields=["executed_by"],
                name="idx_te_executor",
            ),
        ]


class TestPlans(models.Model):
    """测试计划"""

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    product = models.ForeignKey(
        "products.Product",
        on_delete=models.CASCADE,
        verbose_name="产品",
        related_name="test_plans",
    )
    version = models.ForeignKey(
        "products.Version",
        on_delete=models.CASCADE,
        verbose_name="版本",
        related_name="test_plans",
    )
    name = models.CharField("计划名称", max_length=50)
    start_date = models.DateField("开始日期")
    end_date = models.DateField("结束日期")
    scope_desc = models.TextField("测试范围描述", blank=True)
    owner = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        verbose_name="负责人",
        related_name="owned_test_plans",
    )
    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        verbose_name="创建人",
        related_name="created_test_plans",
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "test_plans"
        verbose_name = "测试计划"
        verbose_name_plural = "测试计划"
        constraints = [
            models.CheckConstraint(
                            condition=models.Q(start_date__lte=models.F("end_date")),
                name="check_test_plan_dates",
            )
        ]

        indexes = [
            models.Index(
                fields=["product"],
                name="idx_tp_product",
            ),
            models.Index(
                fields=["version"],
                name="idx_tp_version",
            ),
        ]

    def __str__(self):
        """展示格式: 测试计划名称 | 产品 | 版本 | 开始日期 | 结束日期"""
        return f"{self.name} | {self.product} | {self.version} | {self.start_date} | {self.end_date}"


class TestPlanCases(models.Model):
    """测试计划关联测试用例"""

    test_plan = models.ForeignKey(
        "TestPlans",
        on_delete=models.CASCADE,
        verbose_name="测试计划",
        related_name="test_plan_cases",
    )
    test_case = models.ForeignKey(
        "TestCase",
        on_delete=models.CASCADE,
        verbose_name="测试用例",
        related_name="test_plan_cases",
    )

    pk = models.CompositePrimaryKey("test_plan", "test_case")

    class Meta:
        db_table = "test_plan_cases"
        verbose_name = "测试计划关联测试用例"
        verbose_name_plural = "测试计划关联测试用例"

        indexes = [
            models.Index(
                fields=["test_case"],
                name="idx_tpc_case",
            ),
        ]

    def __str__(self):
        """展示格式: 测试计划 | 测试用例"""
        return f"{self.test_plan} | {self.test_case}"


class TestSheets(models.Model):
    """测试单"""

    class TestSheetStatus(models.TextChoices):
        WAIT = "wait", "未开始"
        DOING = "doing", "进行中"
        DONE = "done", "已完成"

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    test_plan = models.ForeignKey(
        "TestPlans",
        on_delete=models.CASCADE,
        verbose_name="测试计划",
        related_name="test_sheets",
    )
    name = models.CharField("测试单名称", max_length=50)
    assigned_to = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        verbose_name="执行人",
        related_name="assigned_test_sheets",
    )
    status = models.CharField(
        "状态",
        choices=TestSheetStatus.choices,
        max_length=20,
        default=TestSheetStatus.WAIT,
    )
    note = models.TextField("备注", blank=True)
    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        verbose_name="创建人",
        related_name="created_test_sheets",
    )
    started_at = models.DateTimeField("开始时间", null=True, blank=True)
    finished_at = models.DateTimeField("结束时间", null=True, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "test_sheets"
        verbose_name = "测试单"
        verbose_name_plural = "测试单"

        indexes = [
            models.Index(
                fields=["test_plan"],
                name="idx_ts_plan",
            ),
            models.Index(
                fields=["assigned_to"],
                name="idx_ts_assigned",
            ),
        ]

    def __str__(self):
        """展示格式: 测试单名称 | 测试计划 | 执行人 | 状态"""
        return f"{self.name} | {self.test_plan} | {self.assigned_to} | {self.status}"    

class TestSheetCases(models.Model):
    """测试单关联测试用例"""

    test_sheet = models.ForeignKey(
        "TestSheets",
        on_delete=models.CASCADE,
        verbose_name="测试单",
        related_name="test_sheet_cases",
    )
    test_case = models.ForeignKey(
        "TestCase",
        on_delete=models.CASCADE,
        verbose_name="测试用例",
        related_name="test_sheet_cases",
    )

    pk = models.CompositePrimaryKey("test_sheet", "test_case")

    class Meta:
        db_table = "test_sheet_cases"
        verbose_name = "测试单关联测试用例"
        verbose_name_plural = "测试单关联测试用例"

        indexes = [
            models.Index(
                fields=["test_case"],
                name="idx_tsc_case",
            ),
        ]

    def __str__(self):
        """展示格式: 测试单 | 测试用例"""
        return f"{self.test_sheet} | {self.test_case}"