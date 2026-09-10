# -*- coding: utf-8 -*-
"""
NAS算法平台-序列化器
"""
from rest_framework import serializers

from dvadmin.utils.serializers import CustomModelSerializer

from nas.models import NasAlgorithm, NasDataset, NasMetric, NasResult, NasTask
from nas.validation import validate_compatibility, validate_params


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
    # 是否已有搜索出的架构: 供前端判断"重训"按钮是否显示
    has_genotype = serializers.SerializerMethodField(read_only=True)
    search_acc = serializers.SerializerMethodField(read_only=True)
    eval_acc = serializers.SerializerMethodField(read_only=True)
    phase_total_epochs = serializers.SerializerMethodField(read_only=True)

    def _result(self, obj):
        try:
            return obj.result
        except Exception:
            return None

    def get_has_genotype(self, obj):
        result = self._result(obj)
        return bool(result and result.genotype)

    def get_search_acc(self, obj):
        result = self._result(obj)
        return result.best_acc if result else None

    def get_eval_acc(self, obj):
        result = self._result(obj)
        return result.eval_best_acc if result else None

    def get_phase_total_epochs(self, obj):
        """当前阶段的总轮次: 重训用 retrain_params.epochs, 搜索用 params.epochs"""
        if obj.current_phase == "retrain":
            return int((obj.retrain_params or {}).get("epochs") or obj.total_epochs or 0)
        return int((obj.params or {}).get("epochs") or obj.total_epochs or 0)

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
        dataset = attrs.get("dataset")
        params = attrs.get("params") or {}

        # 算法/数据集必须处于启用状态
        if algorithm and not algorithm.status:
            raise serializers.ValidationError(f"算法[{algorithm.name}]已停用, 无法创建任务")
        if dataset and not dataset.status:
            raise serializers.ValidationError(f"数据集[{dataset.name}]已停用, 无法创建任务")

        # 算法-数据集兼容性: 数据集任务类型须在算法支持范围内
        if algorithm and dataset:
            compat_err = validate_compatibility(algorithm, dataset)
            if compat_err:
                raise serializers.ValidationError(compat_err)

        # 用算法默认参数补全用户未提交的参数
        if algorithm and algorithm.default_params:
            merged = dict(algorithm.default_params)
            merged.update(params)
            attrs["params"] = merged

        # 依据参数定义校验类型与取值范围
        if algorithm:
            param_errors = validate_params(algorithm.params_schema, attrs.get("params") or {})
            if param_errors:
                raise serializers.ValidationError("; ".join(param_errors))

        # 未填任务名称时自动生成
        if not attrs.get("task_name"):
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
