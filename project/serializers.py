from django.db.models import Q
from rest_framework import serializers
from django.db import transaction
from django.core.exceptions import ValidationError
from products.models import Product
from project.models import Iterations, Project, ProjectProduct


class ProjectCreateSerializer(serializers.ModelSerializer):
    project_ids = serializers.ListField(
        child=serializers.IntegerField(),
        write_only=True,
        min_length=1,
    )

    class Meta:
        model = Project
        fields = [
            "id",
            "code",
            "name",
            "status",
            "start_date",
            "end_date",
            "product_ids",
        ]
        read_only_fields = ["created_by"]

    def create(self, validated_data):
        """项目至少关联 1 个产品"""
        product_ids = validated_data.pop("product_ids")
        # 校验这些产品 ID 真实存在（防伪造）
        products = Product.objects.filter(id__in=product_ids)
        if len(products) != len(product_ids):
            raise serializers.ValidationError({"product_ids": "存在无效的产品ID"})

        with transaction.atomic():
            project = Project.objects.create(**validated_data)
            ProjectProduct.objects.bulk_create(
                [ProjectProduct(project=project, product=products) for p in products]
            )

        return project


class IterationSerializer(serializers.ModelSerializer):

    class Meta:
        model = Iterations
        fields = "__all__"

    def validate(self, data):
        """校验：1、一个项目同时只能有一个「进行中」迭代
        2、迭代时间范围不能重叠（仅检测状态为「规划中」和
        「进行中」的迭代，已取消的迭代不参与重叠检测）
        """
        project = data.get("project") or (
            self.instance.project if self.instance else None
        )
        status = data.get("status")

        # 只关心「进行中」状态的迭代
        if status == Iterations.IterationStatus.ACTIVE:
            # 查询该项目下是否有其他进行中的迭代
            # 如果是编辑场景，需要排除自己（self.instance）
            query = Iterations.objects.filter(
                project=project, status=Iterations.IterationStatus.ACTIVE
            )
            if self.instance:
                query = query.exclude(pk=self.instance.pk)

            if query.exists():
                raise ValidationError("一个项目同时只能有一个「进行中」迭代")

        start_date = data.get("start_date")
        end_date = data.get("end_date")

        # 校验迭代时间范围不能重叠,只在“规划中”或“进行中”时校验
        if status in [
            Iterations.IterationStatus.PLANNING,
            Iterations.IterationStatus.ACTIVE,
        ]:
            if not all([project, start_date, end_date]):
                return data

            conflicting = Iterations.objects.filter(
                project=project,
                status__in=[
                    Iterations.IterationStatus.PLANNING,
                    Iterations.IterationStatus.ACTIVE,
                ],
            ).filter(Q(start_date__lt=end_date) & Q(end_date__gt=start_date))
            if self.instance:
                conflicting = conflicting.exclude(pk=self.instance.pk)
            if conflicting.exists():
                raise ValidationError(
                    "迭代时间范围与同一项目下的其他迭代存在重叠，请调整时间范围"
                )
        return data
