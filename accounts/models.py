import uuid

from django.contrib.auth.base_user import AbstractBaseUser, BaseUserManager
from django.contrib.auth.models import PermissionsMixin
from django.core.validators import MinLengthValidator
from django.db import models


class RoleScope(models.TextChoices):
    GLOBAL = "global", "全局"
    PRODUCT = "product", "产品"
    PROJECT = "project", "项目"


class Role(models.Model):
    """角色"""

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField("角色编码", max_length=50, unique=True)
    name = models.CharField(
        "角色名称", max_length=50, validators=[MinLengthValidator(2)]
    )
    scope = models.CharField("作用域", max_length=10, choices=RoleScope.choices)
    description = models.TextField("描述", blank=True)
    is_active = models.BooleanField("是否启用", default=True)
    is_system = models.BooleanField("是否系统内置", default=False)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    permissions = models.ManyToManyField(
        "Permission",
        through="RolePermission",
        related_name="roles",
        blank=True,
        verbose_name="权限",
    )

    class Meta:
        db_table = "role"
        verbose_name = "角色"
        verbose_name_plural = "角色"
        indexes = [
            models.Index(
                fields=["scope"],
                condition=models.Q(is_active=True),
                name="idx_roles_scope_active",
            ),
        ]

    def __str__(self):
        return f"{self.name}({self.code})"


class Permission(models.Model):
    """权限"""

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    code = models.CharField("权限编码", max_length=100, unique=True)
    name = models.CharField("权限名称", max_length=100)
    module = models.CharField("所属模块", max_length=50)
    description = models.TextField("描述", blank=True)
    action = models.CharField("操作类型", max_length=50, db_index=True)
    is_active = models.BooleanField("是否启用", default=True)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "permission"
        verbose_name = "权限"
        verbose_name_plural = "权限"
        ordering = ["module", "name"]
        unique_together = (("module", "code"),)

        indexes = [
            models.Index(fields=["module", "action"]),
            models.Index(fields=["is_active", "module"]),
        ]

    def __str__(self):
        return f"{self.module} ({self.name})"


class RolePermission(models.Model):
    """角色-权限关联"""

    role = models.ForeignKey("Role", on_delete=models.CASCADE, verbose_name="角色")
    permission = models.ForeignKey(
        "Permission", on_delete=models.CASCADE, verbose_name="权限"
    )
    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "role_permission"
        verbose_name = "角色-权限关联"
        verbose_name_plural = "角色-权限关联"
        unique_together = (("role", "permission"),)

    def __str__(self):
        return f"{self.role.code} - {self.permission.code}"


class UserManager(BaseUserManager):
    def create_user(self, username, email, password=None, **extra_fields):
        if not username:
            raise ValueError("用户名不能为空")
        if not email:
            raise ValueError("邮箱不能为空")

        user = self.model(
            username=username,
            email=self.normalize_email(email),
            **extra_fields,
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, username, email, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("超级用户必须设置 is_staff=True")
        if extra_fields.get("is_superuser") is not True:
            raise ValueError("超级用户必须设置 is_superuser=True")

        return self.create_user(username, email, password, **extra_fields)


class User(AbstractBaseUser, PermissionsMixin):
    """用户"""

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    username = models.CharField(
        "用户名", max_length=30, unique=True, validators=[MinLengthValidator(3)]
    )
    email = models.EmailField("邮箱", max_length=255, unique=True)
    full_name = models.CharField("全称", max_length=50, blank=True)
    avatar_url = models.URLField("图片地址", max_length=500, blank=True)
    is_active = models.BooleanField("是否启用", default=True)
    is_staff = models.BooleanField("是否为工作人员", default=False)
    created_at = models.DateTimeField("创建时间", auto_now_add=True)
    updated_at = models.DateTimeField("更新时间", auto_now=True)

    USERNAME_FIELD = "username"  # Django 用哪个字段做登录
    REQUIRED_FIELDS = ["email"]  # createsuperuser 时会额外提示输入
    objects = UserManager()  # 把管理器绑定到 User

    class Meta:
        db_table = "user"
        verbose_name = "用户"
        verbose_name_plural = "用户"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(username__regex="^[a-zA-Z0-9_]{3,30}$"),
                name="ck_username_format",
            )
        ]

    def __str__(self):
        if self.full_name:
            return f"{self.full_name}({self.username})"
        return self.username


class UserGlobalRoles(models.Model):

    id = models.UUIDField("主键", primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        "User",
        on_delete=models.CASCADE,
        verbose_name="用户",
        related_name="global_roles",
    )

    role = models.ForeignKey(
        "Role",
        on_delete=models.CASCADE,
        verbose_name="全局角色",
        related_name="user_global_roles",
    )

    created_by = models.ForeignKey(
        "User",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        verbose_name="创建人",
        related_name="created_global_roles",
    )

    created_at = models.DateTimeField("创建时间", auto_now_add=True)

    class Meta:
        db_table = "user_global_roles"
        verbose_name = "用户全局角色"
        verbose_name_plural = "用户全局角色"

        constraints = [
            models.UniqueConstraint(
                fields=["user", "role"], name="uq_user_global_roles"
            )
        ]

    def __str__(self):
        user_name = self.user.username if self.user else "未知用户"
        role_name = self.role.name if self.role else "未知角色"
        return f"{user_name} - {role_name}"
