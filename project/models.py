import uuid

from django.db import models
from django.core.validators import MinLengthValidator, RegexValidator,ValidationError

# Create your models here.

code_validator = RegexValidator(
    regex=r"^[A-Z]{2,10}", message="项目编码必须为 2-10 位大写字母"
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
        "项目名称", max_length=50, validators=[MinLengthValidator(2)]
    )
    description = models.TextField("项目描述", blank=True)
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
                check=models.Q(start_date__lt=models.F("end_date")),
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
            models.Index(fields=["project"], name="idx_pp_project "),
            models.Index(fields=["product"], name="idx_pp_product"),
        ]

    def __str__(self):
        return f"{self.project.name} - {self.product.name}"

class ProjectMember(models.Model):
    '''项目成员'''
    id = models.UUIDField("主键",primary_key = True,default = uuid.uuid4,editable = False)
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
            models.Index(fields=["project"], name="idx_project_members_project "),
            models.Index(fields=["user"], name="idx_project_members_user"),
            models.Index(fields=["role"], name="idx_project_members_role"),
        ]

    def __str__(self):
        return f"{self.project.name} - {self.user.username} - {self.role.name}"


class Iterations(models.Model):
    '''迭代模型'''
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
    name = models.CharField("迭代名称", max_length=50, validators=[MinLengthValidator(2)])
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
                check=models.Q(start_date__lt=models.F("end_date")),
                name="ck_iteration_dates",
            ),
            models.UniqueConstraint(
                fields=["project", "name"],
                name="uq_project_iteration_name",
            ),
        ]

        indexes = [
            models.Index(fields=["project"], name="idx_iterations_project"),
            models.Index(fields=["status"], name="idx_iterations_status"),
        ]

    def __str__(self):
        return f"{self.name}({self.project.name})"