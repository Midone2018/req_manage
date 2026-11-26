from django.db import models
import uuid


# Create your models here.
class Activities(models.Model):
    """动态"""

    class ActionType(models.TextChoices):
        """操作类型"""

        REQUIREMENT_CREATED = "requirement_created", "需求创建"
        REQUIREMENT_STATUS_CHANGED = "requirement_status_changed", "需求状态变更"
        REQUIREMENT_CLOSED = "requirement_closed", "需求关闭"
        PLAN_CREATED = "plan_created", "计划创建"
        PLAN_UPDATED = "plan_updated", "计划更新"
        TASK_CREATED = "task_created", "任务创建"
        TASK_STATUS_CHANGED = "task_status_changed", "任务状态变更"
        TASK_HOURS_LOGGED = "task_hours_logged", "任务工时记录"
        BUG_CREATED = "bug_created", "bug创建"
        BUG_FIXED = "bug_fixed", "bug修复"
        BUG_CLOSED = "bug_closed", "bug关闭"
        TEST_EXECUTED = "test_executed", "测试执行"
        TEST_PLAN_CREATED = "test_plan_created", "测试计划创建"
        TEST_SHEET_CREATED = "test_sheet_created", "测试用例创建"
        VERSION_RELEASED = "version_released", "版本发布"
        ITERATION_STARTED = "iteration_started", "迭代开始"
        ITERATION_COMPLETED = "iteration_completed", "迭代完成"

    class TargetType(models.TextChoices):
        """目标类型"""

        REQUIREMENT = "requirement", "需求"
        PLAN = "plan", "计划"
        TASK = "task", "任务"
        BUG = "bug", "bug"
        TEST_CASE = "test_case", "测试用例"
        TEST_PLAN = "test_plan", "测试计划"
        TEST_SHEET = "test_sheet", "测试单"
        VERSION = "version", "版本"
        ITERATION = "iteration", "迭代"

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        "accounts.User", on_delete=models.CASCADE, verbose_name="用户"
    )
    action_type = models.CharField(
        "操作类型", max_length=50, choices=ActionType.choices
    )
    target_type = models.CharField(
        "目标类型", max_length=50, choices=TargetType.choices
    )
    target_id = models.UUIDField("目标ID")
    target_serial_no = models.CharField(
        "目标编号", max_length=50, blank=True, null=True
    )
    summary = models.CharField("摘要", max_length=500)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "activities"
        verbose_name = "动态"
        verbose_name_plural = "动态"
        ordering = ["-created_at"]

        indexes = [
            models.Index(fields=["-created_at"], name="idx_activities_created"),
        ]

    def __str__(self):
        """展示格式: 用户 | 操作类型 | 目标类型 | 目标ID"""
        return f"{self.user} {self.action_type} {self.target_type} {self.target_id}"


class Notification(models.Model):
    """通知"""

    class NotificationCategory(models.TextChoices):
        """通知类别"""

        REQUIREMENT = "requirement", "需求"
        TASK = "task", "任务"
        BUG = "bug", "bug"
        TEST = "test", "测试"
        SYSTEM = "system", "系统"
        ITERATION = "iteration", "迭代"

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    recipient = models.ForeignKey(
        "accounts.User",
        on_delete=models.CASCADE,
        verbose_name="接收者",
        related_name="notifications_received",
    )
    sender = models.ForeignKey(
        "accounts.User",
        blank=True,
        null=True,
        on_delete=models.SET_NULL,
        verbose_name="发送者",
        related_name="notifications_sent",
    )
    category = models.CharField(
        "通知类别", choices=NotificationCategory.choices, max_length=50
    )
    title = models.CharField("标题", max_length=200)
    content = models.TextField("内容")
    object_type = models.CharField("对象类型", max_length=50, blank=True, null=True)
    object_id = models.UUIDField("对象ID", blank=True, null=True)
    is_read = models.BooleanField("是否已读", default=False)
    read_at = models.DateTimeField("阅读时间", blank=True, null=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "notifications"
        verbose_name = "通知"
        verbose_name_plural = "通知"
        ordering = ["-created_at"]

        indexes = [
            models.Index(fields=["-created_at"], name="idx_notif_time"),
            models.Index(
                fields=["recipient", "is_read"],
                name="idx_notif_recipient_read",
                condition=models.Q(is_read=False),
            ),
            models.Index(
                fields=["recipient", "-created_at"], name="idx_notif_recipient_all"
            ),
        ]

    def __str__(self):
        """展示格式: 接收者 | 发送者 | 标题"""
        return f"{self.recipient} {self.sender} {self.title}"


class NotificationPreferences(models.Model):
    """通知偏好"""

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        "accounts.User", on_delete=models.CASCADE, verbose_name="用户"
    )
    event_type = models.CharField("事件类型", max_length=50)
    in_app_enabled = models.BooleanField("应用内通知", default=True)
    email_enabled = models.BooleanField("邮件通知", default=False)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    class Meta:
        db_table = "notification_preferences"
        verbose_name = "通知偏好"
        verbose_name_plural = "通知偏好"

        constraints = [
            models.UniqueConstraint(
                fields=["user", "event_type"],
                name="uq_notif_pref",
            )
        ]

    def __str__(self):
        return f"{self.user} 的通知偏好"


class AuditLogs(models.Model):
    """审计日志"""

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    table_name = models.CharField("表名", max_length=50)
    operation = models.CharField("操作类型", max_length=20)
    record = models.UUIDField("记录ID", blank=True, null=True)
    actor = models.ForeignKey(
        "accounts.User",
        on_delete=models.SET_NULL,
        verbose_name="操作人",
        blank=True,
        null=True,
    )
    action = models.CharField("操作", max_length=100, blank=True, null=True)
    target_type = models.CharField("目标类型", max_length=50, blank=True, null=True)
    target_id = models.UUIDField("目标ID", blank=True, null=True)
    old_data = models.JSONField("旧数据", blank=True, null=True)
    new_data = models.JSONField("新数据", blank=True, null=True)
    client_addr = models.GenericIPAddressField(
        "客户端IP", protocol="both", unpack_ipv4=True, blank=True, null=True
    )
    application = models.CharField("应用", max_length=100, blank=True, null=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "audit_logs"
        verbose_name = "审计日志"
        verbose_name_plural = "审计日志"

        indexes = [
            models.Index(
                fields=["actor", "-created_at"], name="idx_audit_logs_actor"
            ),
            models.Index(
                fields=["table_name", "-created_at"], name="idx_audit_logs_table"
            ),
            models.Index(fields=["record"], name="idx_audit_logs_record"),
            models.Index(
                fields=["target_type", "-created_at", "target_id"],
                name="idx_audit_logs_target",
            ),
        ]

    def __str__(self):
        """展示格式: 表名 | 操作类型 | 记录ID | 操作人 | 创建时间"""
        return (
            f"审计日志: {self.table_name} | {self.operation} | "
            f"{self.record} | {self.actor} | {self.created_at}"
        )

