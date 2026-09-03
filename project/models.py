import uuid

from django.db import models
from django.core.validators import MinLengthValidator, RegexValidator

# Create your models here.

code_validator = RegexValidator(
    regex = r"^[A-Z]{2,10}",
    message = "项目编码必须为 2-10 位大写字母"
)

class Project(models.Model):
    class ProjectStatus(models.TextChoices):
        PLANNING = 'planning','规划中' 
        IN_PROGRESS = 'active', '进行中'
        COMPLETED = 'completed', '已完成'
        SUSPENDED = 'suspended', '已暂停'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField("项目编号",max_length=10, unique=True, editable = False,validators=[code_validator])
    name = models.CharField("项目名称",max_length=50, validators=[MinLengthValidator(2)])
    description = models.TextField("项目描述", blank=True)
    status = models.CharField("项目状态",choices = ProjectStatus.choices,default = ProjectStatus.PLANNING)
    start_date = models.DateField("开始日期")
    end_date = models.DateField("结束日期")
    created_by = models.ForeignKey("accounts.User", on_delete=models.PROTECT,verbose_name="创建人")
    deleted_at = models.DateTimeField("删除时间", blank=True,null=True)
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

        indexes = [models.Index(fields = ["status"],name = "idx_projects_status",condition = models.Q(deleted_at__isnull=True))]


        