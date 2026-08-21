# -*- coding: utf-8 -*-
"""
NAS算法平台-序列化器
"""
from rest_framework import serializers

from dvadmin.utils.serializers import CustomModelSerializer

from nas.models import NasAlgorithm, NasDataset, NasMetric, NasResult, NasTask


class NasAlgorithmSerializer(CustomModelSerializer):
    """算法-序列化器"""

    class Meta:
        model = NasAlgorithm
        fields = "__all__"
        read_only_fields = ["id"]


class NasDatasetSerializer(CustomModelSerializer):
    """数据集-序列化器"""

    class Meta:
        model = NasDataset
        fields = "__all__"
        read_only_fields = ["id"]


class NasTaskSerializer(CustomModelSerializer):
    """任务-序列化器(列表/详情), 附带算法与数据集名称便于前端展示"""

    algorithm_name = serializers.CharField(source="algorithm.name", read_only=True)
    dataset_name = serializers.CharField(source="dataset.name", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    creator_name = serializers.CharField(source="creator.name", read_only=True, default=None)

    class Meta:
        model = NasTask
        fields = "__all__"
        read_only_fields = ["id"]


class NasTaskCreateSerializer(CustomModelSerializer):
    """任务-创建序列化器: 创建时自动用算法默认参数补全未填写的参数"""

    # 任务名称可不填, 由 validate 自动生成
    task_name = serializers.CharField(required=False, allow_blank=True, max_length=100)

    class Meta:
        model = NasTask
        fields = "__all__"
        read_only_fields = ["id"]

    def validate(self, attrs):
        algorithm = attrs.get("algorithm")
        params = attrs.get("params") or {}
        # 用算法默认参数补全用户未提交的参数
        if algorithm and algorithm.default_params:
            merged = dict(algorithm.default_params)
            merged.update(params)
            attrs["params"] = merged
        # 未填任务名称时自动生成
        if not attrs.get("task_name"):
            dataset = attrs.get("dataset")
            attrs["task_name"] = f"{algorithm.name}-{dataset.name if dataset else ''}"
        total_epochs = attrs.get("params", {}).get("epochs")
        if total_epochs:
            attrs["total_epochs"] = int(total_epochs)
        return attrs


class NasMetricSerializer(CustomModelSerializer):
    """训练指标-序列化器"""

    class Meta:
        model = NasMetric
        fields = "__all__"
        read_only_fields = ["id"]


class NasResultSerializer(CustomModelSerializer):
    """搜索结果-序列化器"""

    class Meta:
        model = NasResult
        fields = "__all__"
        read_only_fields = ["id"]
