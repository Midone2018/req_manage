from rest_framework import serializers
from .models import Requirements

class RequirementCreateSerializer(serializers.ModelSerializer):
    """创建需求序列化器：仅开放基础信息，状态由后端默认设为草稿"""
    class Meta:
        model = Requirements
        fields = [
            "title", "description", "type", "priority", 
            "source", "product", "module", "parent", "assigned_to",
        ]

class RequirementUpdateSerializer(serializers.ModelSerializer):
    """更新需求序列化器：允许修改状态及关闭原因，但禁止修改所属产品"""
    class Meta:
        model = Requirements
        fields = [
            "title", "description", "type", "priority", 
            "source", "module", "parent", "assigned_to",
            "status", "close_reason", "close_note",
        ]

    def validate_status(self, value):
        """自定义校验：防止非法的状态流转"""
        instance = self.instance
        # 示例：如果需求已经是 CLOSED 状态，则不允许再修改状态
        if instance.status == Requirements.Status.CLOSED:
            raise serializers.ValidationError("已关闭的需求无法再更改状态")
        
        # 示例：如果要变更为已关闭，必须提供关闭原因
        if value == Requirements.Status.CLOSED and not self.initial_data.get("close_reason"):
            raise serializers.ValidationError("关闭需求必须提供关闭原因")
            
        return value