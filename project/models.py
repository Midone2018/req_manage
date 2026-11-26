from django.utils import timezone
import uuid

from django.db import models, transaction
from django.core.validators import MinLengthValidator, RegexValidator, ValidationError

from accounts.models import RoleScope

# Create your models here.

code_validator = RegexValidator(
    regex=r"^[A-Z]{2,10}$", message="项目编码必须为 2-10 位大写字母"
)


class Project(models.Model):
    """项目模型"""

    class ProjectStatus(models.TextChoices):
        PLANNING = "planning", "规划中"
        IN_PROGRESS = "active", "进行中"
        COMPLETED = "completed", "已完成"
        SUSPENDED = "suspended", "已暂停"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField(
        "项目编号",
        max_length=10,
        unique=True,
        editable=False,
        validators=[code_validator],
    )
    name = models.CharField(
        "项目名称", max_length=50, validators=[MinLengthValidator(2)], unique=True
    )
    description = models.CharField("项目描述", max_length=500, blank=True)
    status = models.CharField(
        "项目状态", choices=ProjectStatus.choices, default=ProjectStatus.PLANNING
    )
    start_date = models.DateField("开始日期")
    end_date = models.DateField("结束日期")
    created_by = models.ForeignKey(
        "accounts.User", on_delete=models.PROTECT, verbose_name="创建人"
    )
    deleted_at = models.DateTimeField("删除时间", blank=True, null=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "projects"
        verbose_name = "项目"
        verbose_name_plural = "项目"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(start_date__lt=models.F("end_date")),
                name="ck_project_dates",
            ),
        ]

        indexes = [
            models.Index(
                fields=["status"],
                name="idx_projects_status",
                condition=models.Q(deleted_at__isnull=True),
            )
        ]

    def clean(self):
        """供 ModelForm / Admin / DRF 调用的校验（表单层自动触发）"""
        super().clean()
        if self.pk:
            try:
                original = type(self).objects.only("code").get(pk=self.pk)
                if original.code != self.code:
                    raise ValidationError({"code": "项目编码一旦创建，不可修改！"})
            except type(self).DoesNotExist:
                pass  # 新增时不校验

    def save(self, *args, **kwargs):
        # ① 拦截显式 update_fields=['code']
        update_fields = kwargs.get("update_fields")
        if update_fields is not None:
            update_fields = list(update_fields)
            if "code" in update_fields:
                raise ValueError("项目编码创建后不可通过 update_fields 修改！")
            kwargs["update_fields"] = update_fields

        # ② 兜底：视图直接调 obj.save()（不走表单）时也能拦住
        #    （走表单时 clean 已查过一次，这里最多重复一次查询，可接受）
        if self.pk:
            original = type(self).objects.only("code").filter(pk=self.pk).first()
            if original and original.code != self.code:
                raise ValueError("项目编码创建后不可修改！")

        super().save(*args, **kwargs)

    def delete(self, using=None, keep_parents=False):

        if self.status == self.ProjectStatus.IN_PROGRESS:
            raise ValidationError("进行中的项目不可删除，请先暂停或完成")
        if self.deleted_at:
            return

        self.deleted_at = timezone.now()
        self.save(update_fields=["deleted_at"])

    def __str__(self):
        return f"{self.name}({self.code})"


class ProjectProduct(models.Model):
    """项目-产品关联"""

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        "Project",
        on_delete=models.CASCADE,
        related_name="project_products",
        verbose_name="项目",
    )
    product = models.ForeignKey(
        "products.Product",
        on_delete=models.CASCADE,
        related_name="product_projects",
        verbose_name="产品",
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "project_products"
        verbose_name = "项目-产品关联"
        verbose_name_plural = "项目-产品关联"

        ## 联合唯一
        constraints = [
            models.UniqueConstraint(
                fields=["project", "product"],
                name="unique_project_product",
            )
        ]

        indexes = [
            models.Index(fields=["project"], name="idx_pp_project"),
            models.Index(fields=["product"], name="idx_pp_product"),
        ]

    def delete(self, *args, **kwargs):
        """不允许删除项目最后一个关联产品"""
        if self.project.project_products.count() <= 1:
            raise ValidationError("项目至少需要关联 1 个产品，不能删除最后一个！")
        super().delete(*args, **kwargs)

    def __str__(self):
        return f"{self.project.name} - {self.product.name}"


class ProjectMember(models.Model):
    """项目成员"""

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        "Project",
        on_delete=models.CASCADE,
        related_name="project_members",
        verbose_name="项目",
    )
    user = models.ForeignKey(
        "accounts.User",
        on_delete=models.CASCADE,
        related_name="user_projects",
        verbose_name="用户",
    )
    role = models.ForeignKey(
        "accounts.Role",
        on_delete=models.RESTRICT,
        verbose_name="角色",
    )
    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="created_project_members",
        verbose_name="创建人",
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "project_members"
        verbose_name = "项目成员"
        verbose_name_plural = "项目成员"

        constraints = [
            models.UniqueConstraint(
                fields=["project", "user"],
                name="uq_project_members",
            )
        ]

        indexes = [
            models.Index(fields=["project"], name="idx_project_members_project"),
            models.Index(fields=["user"], name="idx_project_members_user"),
            models.Index(fields=["role"], name="idx_project_members_role"),
        ]

    def clean(self):
        super().clean()
        # 成员角色必须属于"项目域"
        if self.role_id and self.role.scope != RoleScope.PROJECT:
            raise ValidationError({"role": "项目成员只能使用项目域角色！"})

    def delete(self, *args, **kwargs):
        if self.user_id == self.project.created_by_id:
            raise ValidationError("不能移除项目的创建者！")

        if self.role.code == "projectAdmin":
            admin_count = ProjectMember.objects.filter(
                project=self.project,
                role__code="projectAdmin",
            ).count()
            if admin_count <= 1:
                raise ValidationError("项目至少需要保留一个项目管理员！")

        super().delete(*args, **kwargs)

    def __str__(self):
        return f"{self.project.name} - {self.user.username} - {self.role.name}"


class Iterations(models.Model):
    """迭代模型"""

    class IterationStatus(models.TextChoices):
        PLANNING = "planning", "规划中"
        ACTIVE = "active", "进行中"
        COMPLETED = "completed", "已完成"
        CANCELLED = "cancelled", "已取消"

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(
        "Project",
        on_delete=models.CASCADE,
        related_name="iterations",
        verbose_name="项目",
    )
    name = models.CharField(
        "迭代名称", max_length=50, validators=[MinLengthValidator(2)]
    )
    goal = models.TextField("迭代目标", blank=True)
    start_date = models.DateField("开始日期")
    end_date = models.DateField("结束日期")
    status = models.CharField(
        "迭代状态", choices=IterationStatus.choices, default=IterationStatus.PLANNING
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "iterations"
        verbose_name = "迭代"
        verbose_name_plural = "迭代"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(start_date__lt=models.F("end_date")),
                name="ck_iteration_dates",
            ),
            models.UniqueConstraint(
                fields=["project", "name"],
                name="uq_project_iteration_name",
            ),
        ]

        indexes = [
            models.Index(fields=["project"], name="idx_iterations_project"),
            models.Index(fields=["project", "status"], name="idx_iterations_status"),
        ]

    def clean(self):
        super().clean()

        if self.status == Iterations.IterationStatus.ACTIVE:
            # 查询该项目下是否有其他进行中的迭代
            query = Iterations.objects.filter(
                project=self.project, status=Iterations.IterationStatus.ACTIVE
            )
            if self.pk:
                query = query.exclude(pk=self.pk)

            if query.exists():
                raise ValidationError("一个项目同时只能有一个「进行中」迭代")

        # 1. 跳过没有项目或日期的实例
        if not self.project_id or not self.start_date or not self.end_date:
            return

        # 2. 只关心「规划中」和「进行中」的迭代
        if self.status not in (
            self.IterationStatus.PLANNING,
            self.IterationStatus.ACTIVE,
        ):
            return

        # 3. 查询该项目下可能与当前迭代冲突的其他迭代
        conflicting = Iterations.objects.filter(
            project=self.project,
            status__in=[self.IterationStatus.PLANNING, self.IterationStatus.ACTIVE],
        ).filter(
            models.Q(start_date__lt=self.end_date)
            & models.Q(end_date__gt=self.start_date)
        )

        # 4. 如果是编辑已有迭代，需要排除自身
        if self.pk:
            conflicting = conflicting.exclude(pk=self.pk)

        if conflicting.exists():
            raise ValidationError(
                {"迭代时间范围与同一项目下的其他迭代存在重叠，请调整时间范围"}
            )

    def __str__(self):
        return f"{self.name}({self.project.name})"


class ProjectRequirements(models.Model):
    """项目-需求关联"""

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    requirement = models.ForeignKey(
        "requirements.Requirements",
        on_delete=models.CASCADE,
        unique=False,
        related_name="requirement_projects",
        verbose_name="需求",
    )
    iteration = models.ForeignKey(
        "Iterations",
        on_delete=models.SET_NULL,
        related_name="iteration_requirements",
        null=True,
        blank=True,
        verbose_name="迭代",
    )
    project = models.ForeignKey(
        "Project",
        on_delete=models.CASCADE,
        related_name="project_requirements",
        verbose_name="项目",
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "project_requirements"
        verbose_name = "项目-需求关联"
        verbose_name_plural = "项目-需求关联"

        indexes = [
            models.Index(fields=["project"], name="idx_pr_project"),
            models.Index(fields=["iteration"], name="idx_pr_iteration"),
        ]

    def __str__(self):
        """展示格式：项目名称 | 需求编号 标题 | 迭代名称"""
        iteration = self.iteration.name if self.iteration else "未分配迭代"
        return (
            f"{self.project.name} | "
            f"{self.requirement.serial_no} {self.requirement.title} | "
            f"{iteration}"
        )


class Tasks(models.Model):
    """任务"""

    class TaskPriority(models.TextChoices):
        P0 = "P0", "P0 紧急"
        P1 = "P1", "P1 高"
        P2 = "P2", "P2 中"
        P3 = "P3", "P3 低"

    class TaskStatus(models.TextChoices):
        WAIT = "wait", "等待中"
        DOING = "doing", "进行中"
        DONE = "done", "已完成"
        PAUSED = "paused", "已暂停"
        CANCELLED = "cancelled", "已取消"
        CLOSED = "closed", "已关闭"

    class TaskType(models.TextChoices):
        DESIGN = "design", "设计"
        FRONTEND = "frontend", "前端"
        BACKEND = "backend", "后端"
        REQUIREMENT = "requirement", "需求"
        TESTING = "testing", "测试"
        RESEARCH = "research", "研究"
        UI = "ui", "界面"
        OTHER = "other", "其他"

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    serial_no = models.CharField("任务编号", max_length=20, unique=True, editable=False)
    iteration = models.ForeignKey(
        "Iterations",
        on_delete=models.CASCADE,
        related_name="tasks",
        verbose_name="迭代",
    )
    requirement = models.ForeignKey(
        "requirements.Requirements",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="tasks",
        verbose_name="需求",
    )
    title = models.CharField(
        "任务标题", max_length=200, validators=[MinLengthValidator(5)]
    )
    task_type = models.CharField("任务类型", choices=TaskType.choices)
    priority = models.CharField(
        "优先级", max_length=2, choices=TaskPriority.choices, default=TaskPriority.P2
    )
    status = models.CharField(
        "任务状态", choices=TaskStatus.choices, default=TaskStatus.WAIT
    )
    assigned_to = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="assigned_tasks",
        verbose_name="指派给",
    )
    estimate_hours = models.DecimalField("预计工时", max_digits=8, decimal_places=1)
    consumed_hours = models.DecimalField(
        "已消耗工时", max_digits=8, decimal_places=1, default=0
    )
    remaining_hours = models.DecimalField(
        "剩余工时", max_digits=8, decimal_places=1, default=0
    )
    due_date = models.DateField("截止日期", null=True, blank=True)
    description = models.TextField("任务描述", blank=True)
    created_by = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="created_tasks",
        verbose_name="创建人",
    )
    finished_at = models.DateTimeField("完成时间", null=True, blank=True)
    closed_at = models.DateTimeField("关闭时间", null=True, blank=True)
    closed_reason = models.CharField("关闭原因", max_length=30, blank=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)
    deleted_at = models.DateTimeField("删除时间", null=True, blank=True)

    class Meta:
        db_table = "tasks"
        verbose_name = "任务"
        verbose_name_plural = "任务"

        constraints = [
            models.CheckConstraint(
                condition=models.Q(estimate_hours__gt=0),
                name="ck_tasks_estimate",
            ),
            models.CheckConstraint(
                condition=models.Q(consumed_hours__gte=0),
                name="ck_tasks_consumed_hours_non_negative",
            ),
            # 剩余工时不允许为负
            models.CheckConstraint(
                condition=models.Q(remaining_hours__gte=0),
                name="ck_tasks_remaining_hours_non_negative",
            ),
        ]

        indexes = [
            models.Index(fields=["iteration"], name="idx_tasks_iteration"),
            models.Index(
                fields=["assigned_to"],
                name="idx_tasks_assigned",
                condition=~models.Q(status__in=["done", "closed", "cancelled"]),
            ),
            models.Index(
                fields=["iteration", "status"],
                name="idx_tasks_status",
            ),
            models.Index(
                fields=["requirement"],
                name="idx_tasks_requirement",
                condition=models.Q(requirement__isnull=False),
            ),
        ]

    def clean(self):
        super().clean()
        if not self.requirement_id or not self.iteration_id:
            return
        project = self.iteration.project

        requirement_product_id = self.requirement.product_id

        project_product_ids = project.project_products.values_list(
            "product_id", flat=True
        )

        if requirement_product_id not in project_product_ids:
            raise ValidationError("关联需求必须属于当前项目关联的产品")

    def save(self, *args, **kwargs):

        # 已关闭的任务不可编辑
        if self.pk:
            old = type(self).objects.only("status").filter(pk=self.pk).first()
            if old and old.status == self.TaskStatus.CLOSED:
                if self.status == self.TaskStatus.CLOSED:
                    raise ValidationError("已关闭的任务不可编辑，请先重开！")

        # 只新增时生成编号
        if self._state.adding:
            if self.serial_no:
                raise ValidationError(
                    {"serial_no": "任务编号由系统自动生成，不能手动设置"}
                )

            with transaction.atomic():
                self._generate_serial_no()
                super().save(*args, **kwargs)
            return
        super().save(*args, **kwargs)

    def _generate_serial_no(self):
        # 锁住计数器行，并发安全地取号
        sequence, _ = TaskSequence.objects.select_for_update().get_or_create(
                    pk=1, defaults={"next_number": 1000}
        )
        number = sequence.next_number
        sequence.next_number = number + 1
        sequence.save(update_fields=["next_number"])

        self.serial_no = f"T-{number}"

    def delete(self, *args,**kwargs):

        if self.deleted_at:
            return
        self.deleted_at = timezone.now()
        self.save(update_fields=["deleted_at"])

    def __str__(self):
        """展示格式：任务编号 | 任务标题 | 所属迭代 | 状态"""
        iteration = self.iteration.name if self.iteration else "未分配迭代"
        return (
            f"{self.serial_no} | "
            f"{self.title} | "
            f"{iteration} | "
            f"{self.get_status_display()}"
        )


class TaskSequence(models.Model):
    """任务编号全局计数器（设计文档：T-{全局自增}）"""

    id = models.PositiveSmallIntegerField(
        "主键", primary_key=True, default=1
    )  # 固定单行
    next_number = models.PositiveIntegerField("下一个编号", default=1000)  # 起始 1000

    class Meta:
        db_table = "task_sequences"
        verbose_name = "任务编号序列"
        verbose_name_plural = "任务编号序列"

    def __str__(self):
        return f"TaskSequence(next_number={self.next_number})"


class TaskHours(models.Model):
    """任务工时记录"""

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    task = models.ForeignKey(
        "Tasks",
        on_delete=models.CASCADE,
        related_name="task_hours",
        verbose_name="任务",
    )
    user = models.ForeignKey(
        "accounts.User",
        on_delete=models.PROTECT,
        related_name="task_hours",
        verbose_name="用户",
    )
    hours = models.DecimalField("本次消耗工时", max_digits=8, decimal_places=1)
    remaining = models.DecimalField("剩余工时", max_digits=8, decimal_places=1)
    work_note = models.CharField("工作日志", max_length=500, blank=True)
    work_date = models.DateField("工作日期", default=timezone.localdate)
    is_void = models.BooleanField("是否作废", default=False)
    created_at = models.DateTimeField("创建时间", auto_now_add=True, blank=True)

    class Meta:
        db_table = "task_hours"
        verbose_name = "任务工时记录"
        verbose_name_plural = "任务工时记录"

        constraints = [
            models.CheckConstraint(
                condition=models.Q(hours__gt=0),
                name="ck_task_hours_positive",
            ),
        ]

        indexes = [
            models.Index(fields=["task"], name="idx_task_hours_task"),
            models.Index(
                fields=["user"],
                name="idx_task_hours_user",
            ),
            models.Index(
                fields=["work_date"],
                name="idx_task_hours_date",
            ),
            models.Index(
                fields=["task"],
                name="idx_task_hours_active",
                condition=models.Q(is_void=False),
            ),
        ]

    def delete(self, *args, **kwargs):
        if self.is_void:
            return
        self.is_void = True
        self.save(update_fields=["is_void"])

    def __str__(self):
        """展示格式：用户ID | 用户名 | 本次工时 | 工作日志 | 工作日期"""
        user_name = self.user.username if self.user else "未知用户"
        return (
            f"{self.user_id} | "
            f"{user_name} | "
            f"{self.hours} | "
            f"{self.work_note} | "
            f"{self.work_date}"
        )
