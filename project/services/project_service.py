import logging
from django.db import transaction
from django.core.exceptions import ValidationError
from django.utils import timezone

from project.models import Project, ProjectMember
from project.services.base import BaseService

logger = logging.getLogger(__name__)

class ProjectService(BaseService):
    """项目相关的业务逻辑"""

    @staticmethod
    def create_project(validated_data, creator):
        """
        创建项目并自动添加创建者为管理员
        
        Args:
            validated_data: 序列化器校验通过的数据（dict）
            creator: 当前登录用户（User 实例）
            
        Returns:
            Project: 创建成功的项目实例
            
        Raises:
            ValidationError: 业务规则校验失败时抛出
        """
        with transaction.atomic():
            # 创建项目
            project = Project.objects.create(
                **validated_data,
                created_by = creator
            )

            # 自动添加创建者为项目管理员
            ProjectMember.objects.get_or_create(
                project = project,
                user=creator,
                defaults={"role": ProjectMember.role.ADMIN}
            )

            # 记录审计日志
            ProjectService.log_operation(
                user=creator,
                action="create_project",
                obj=project,
                detail={"code": project.code, "name": project.name},
            )
            logger.info(f"项目 {project.code} 由 {creator.username} 创建")

            return project

    @staticmethod
    def update_project(project, validated_data, updater):
        """
        更新项目（包含业务规则校验）
        
        Args:
            project: 待更新的项目实例
            validated_data: 校验通过的数据
            updater: 当前操作用户
            
        Returns:
            Project: 更新后的项目实例
            
        Raises:
            ValidationError: 业务规则不满足时抛出
        """
        with transaction.atomic():
            # 业务规则：进行中的项目不可修改状态
            if project.status == Project.ProjectStatus.IN_PROGRESS:
                if "status" in validated_data:
                    raise ValidationError(
                        {"status": "进行中的项目不可直接修改状态，请先暂停或完成"}
                    )
            
            # 业务规则：项目标识创建后不可修改（已在模型层兜底）
            if "code" in validated_data and validated_data["code"] != project.code:
                raise ValidationError({"code": "项目标识创建后不可修改"})

            # 更新字段
            for key, value in validated_data.items():
                setattr(project, key, value)
            project.save(update_fields=validated_data.keys())
            
            # 记录审计日志
            ProjectService.log_operation(
                user=updater,
                action="update_project",
                obj=project,
                detail={"updated_fields": list(validated_data.keys())},
            )
            
            logger.info(f"项目 {project.code} 由 {updater.username} 更新")
            return project

    @staticmethod
    def delete_project(project, deleter):
        """
        软删除项目（进行中的项目不可删除）
        
        Args:
            project: 待删除的项目实例
            deleter: 当前操作用户
            
        Raises:
            ValidationError: 业务规则不满足时抛出
        """
        with transaction.atomic():
            # 业务规则：进行中的项目不可删除
            if project.status == Project.Status.ACTIVE:
                raise ValidationError("进行中的项目不可删除，请先暂停或完成")
            
            # 执行软删除（调用模型层的 delete 方法）
            project.delete()  # 这会触发你重写的 delete() 方法
            
            # 记录审计日志
            ProjectService.log_operation(
                user=deleter,
                action="delete_project",
                obj=project,
                detail={"deleted_at": timezone.now().isoformat()},
            )
            
            logger.info(f"项目 {project.code} 由 {deleter.username} 软删除")