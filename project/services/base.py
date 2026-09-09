import logging
from django.db import transaction
from django.utils import timezone

class BaseService:
    """Service 层基类，提供公共方法"""

    @staticmethod
    def log_operation(user,action,obj,detail=None):
        """
        记录操作日志（写入 audit_logs 表）
        
        Args:
            user: 操作用户
            action: 操作名称（如 "create_project"）
            obj: 操作对象（如 Project 实例）
            detail: 额外信息（dict）
        """
        logging.info(
            f"[{action}] User {user.username} operated on {obj.__class__.__name__} {obj.pk}"
        )

    @staticmethod
    def check_business_rule(condition, message):
        """
        业务规则校验：如果条件不满足，抛出 ValidationError
        
        Args:
            condition: 布尔表达式
            message: 错误信息
            
        Raises:
            ValidationError: 条件为 False 时抛出
        """
        if not condition:
            from django.core.exceptions import ValidationError
            raise ValidationError(message)