# -*- coding: utf-8 -*-
"""
NAS算法平台-序列化器
"""
from django.db import transaction
from rest_framework import serializers

from dvadmin.utils.serializers import CustomModelSerializer

from nas.algorithms.capabilities import (
    algorithm_supports_phase,
    get_effective_capabilities,
    has_search_result,
)
from nas.algorithms.presets import get_preset_catalog
from nas.algorithms.registry import load_runner_module
from nas.scaffold import (
    DEFAULT_CAPABILITIES,
    DEFAULT_DEFAULT_PARAMS,
    DEFAULT_PARAMS_SCHEMA,
    build_scaffold_next_steps,
    default_entry,
    normalize_algorithm_code,
    scaffold_algorithm,
)
from nas.errors import humanize_error_msg
from nas.models import NasAlgorithm, NasDataset, NasExperimentGroup, NasMetric, NasResult, NasTask
from nas.services import read_task_log_tail
from nas.validation import (
    resolve_phase_total_epochs,
    resolve_search_total_epochs,
    validate_compatibility,
    validate_dataset_ready,
    validate_params,
)


class NasAlgorithmSerializer(CustomModelSerializer):
    """算法-序列化器: 创建时自动生成 runner 脚手架并校验 entry 可加载"""

    capabilities_normalized = serializers.SerializerMethodField(read_only=True)
    preset_catalog = serializers.SerializerMethodField(read_only=True)

    def get_capabilities_normalized(self, obj):
        return get_effective_capabilities(obj)

    def get_preset_catalog(self, obj):
        return get_preset_catalog(obj)

    def validate_code(self, value):
        code = normalize_algorithm_code(value)
        if not code.isidentifier():
            raise serializers.ValidationError("算法标识仅支持小写字母、数字与下划线")
        return code

    def _apply_create_defaults(self, attrs):
        code = attrs["code"]
        if not (attrs.get("entry") or "").strip():
            attrs["entry"] = default_entry(code)
        if not attrs.get("params_schema"):
            attrs["params_schema"] = dict(DEFAULT_PARAMS_SCHEMA)
        if not attrs.get("default_params"):
            attrs["default_params"] = dict(DEFAULT_DEFAULT_PARAMS)
        if not attrs.get("capabilities"):
            attrs["capabilities"] = dict(DEFAULT_CAPABILITIES)
        return attrs

    def _validate_runner_loadable(self, attrs, instance=None):
        entry = (attrs.get("entry") or (instance.entry if instance else "") or "").strip()
        if not entry:
            raise serializers.ValidationError({"entry": "运行入口不能为空"})
        code = attrs.get("code") or (instance.code if instance else "")
        probe = type("AlgoProbe", (), {"code": code, "entry": entry})()
        if load_runner_module(probe) is None:
            raise serializers.ValidationError(
                {"entry": f"无法加载 runner 模块: {entry}。请确认 runner.py 已生成且语法正确"}
            )

    def validate(self, attrs):
        attrs = super().validate(attrs)
        instance = getattr(self, "instance", None)
        if instance is None:
            attrs = self._apply_create_defaults(attrs)
        else:
            entry = (attrs.get("entry") or instance.entry or "").strip()
            if entry:
                attrs["entry"] = entry
        return attrs

    @transaction.atomic
    def create(self, validated_data):
        code = validated_data["code"]
        name = validated_data.get("name") or code
        scaffold_result = scaffold_algorithm(code, name, force=False)
        self._scaffold_meta = {
            **scaffold_result,
            "runner_loaded": False,
            "next_steps": [],
        }
        instance = super().create(validated_data)
        runner_loaded = load_runner_module(instance) is not None
        self._scaffold_meta["runner_loaded"] = runner_loaded
        self._scaffold_meta["next_steps"] = build_scaffold_next_steps(scaffold_result, runner_loaded)
        if not runner_loaded:
            raise serializers.ValidationError(
                {"entry": f"runner 脚手架已生成, 但模块加载失败: {instance.entry}"}
            )
        return instance

    def update(self, instance, validated_data):
        merged = {
            "code": validated_data.get("code", instance.code),
            "entry": validated_data.get("entry", instance.entry),
        }
        if "entry" in validated_data or "code" in validated_data:
            self._validate_runner_loadable(merged, instance)
        return super().update(instance, validated_data)

    class Meta:
        model = NasAlgorithm
        fields = "__all__"
        read_only_fields = ["id"]
        extra_kwargs = {
            "entry": {"required": False, "allow_blank": True},
            "params_schema": {"required": False},
            "default_params": {"required": False},
            "capabilities": {"required": False},
        }


class NasDatasetSerializer(CustomModelSerializer):
    """数据集-序列化器"""

    data_source_type = serializers.SerializerMethodField(read_only=True)
    data_source_label = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = NasDataset
        fields = "__all__"
        read_only_fields = ["id"]

    def get_data_source_type(self, obj):
        from nas.datasets.meta import resolve_data_source_type

        return resolve_data_source_type(getattr(obj, "code", None))

    def get_data_source_label(self, obj):
        from nas.datasets.meta import resolve_data_source_label

        return resolve_data_source_label(getattr(obj, "code", None))


class NasTaskSerializer(CustomModelSerializer):
    """任务-序列化器(列表/详情), 附带算法与数据集名称便于前端展示"""

    algorithm_name = serializers.CharField(source="algorithm.name", read_only=True)
    algorithm_code = serializers.CharField(source="algorithm.code", read_only=True)
    algorithm_params_schema = serializers.SerializerMethodField(read_only=True)
    algorithm_capabilities = serializers.SerializerMethodField(read_only=True)
    dataset_name = serializers.CharField(source="dataset.name", read_only=True)
    status_label = serializers.CharField(source="get_status_display", read_only=True)
    creator_name = serializers.CharField(source="creator.name", read_only=True, default=None)
    has_genotype = serializers.SerializerMethodField(read_only=True)
    has_search_result = serializers.SerializerMethodField(read_only=True)
    supports_retrain = serializers.SerializerMethodField(read_only=True)
    search_acc = serializers.SerializerMethodField(read_only=True)
    eval_acc = serializers.SerializerMethodField(read_only=True)
    phase_total_epochs = serializers.SerializerMethodField(read_only=True)
    error_msg_display = serializers.SerializerMethodField(read_only=True)
    error_log_tail = serializers.SerializerMethodField(read_only=True)
    experiment_group_name = serializers.CharField(source="experiment_group.name", read_only=True, default=None)

    def _request_lang(self):
        request = self.context.get("request")
        if not request:
            return "zh"
        lang = request.query_params.get("lang") or request.META.get("HTTP_ACCEPT_LANGUAGE", "zh")
        return "en" if str(lang).lower().startswith("en") else "zh"

    def _result(self, obj):
        try:
            return obj.result
        except Exception:
            return None

    def get_algorithm_params_schema(self, obj):
        if not obj.algorithm_id:
            return {}
        return obj.algorithm.params_schema or {}

    def get_algorithm_capabilities(self, obj):
        if not obj.algorithm_id:
            return get_effective_capabilities(None)
        return get_effective_capabilities(obj.algorithm)

    def get_has_genotype(self, obj):
        result = self._result(obj)
        return bool(result and result.genotype)

    def get_has_search_result(self, obj):
        return has_search_result(self._result(obj))

    def get_supports_retrain(self, obj):
        if not obj.algorithm_id:
            return False
        if not algorithm_supports_phase(obj.algorithm, "retrain"):
            return False
        return has_search_result(self._result(obj))

    def get_search_acc(self, obj):
        result = self._result(obj)
        return result.best_acc if result else None

    def get_eval_acc(self, obj):
        result = self._result(obj)
        return result.eval_best_acc if result else None

    def get_phase_total_epochs(self, obj):
        return resolve_phase_total_epochs(obj)

    def get_error_msg_display(self, obj):
        return humanize_error_msg(obj.error_msg, lang=self._request_lang())

    def get_error_log_tail(self, obj):
        if obj.status != "failed":
            return None
        return read_task_log_tail(obj, lines=30)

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
            ds_err = validate_dataset_ready(dataset)
            if ds_err:
                raise serializers.ValidationError(ds_err)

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
        total_epochs = resolve_search_total_epochs(algorithm, attrs.get("params") or {})
        if total_epochs:
            attrs["total_epochs"] = total_epochs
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


class NasExperimentGroupSerializer(CustomModelSerializer):
    """实验组序列化器"""

    algorithm_name = serializers.CharField(source="algorithm.name", read_only=True)
    dataset_name = serializers.CharField(source="dataset.name", read_only=True)
    task_count = serializers.SerializerMethodField(read_only=True)

    def get_task_count(self, obj):
        return obj.tasks.count()

    class Meta:
        model = NasExperimentGroup
        fields = "__all__"
        read_only_fields = ["id", "status"]

    def validate(self, attrs):
        algorithm = attrs.get("algorithm") or getattr(self.instance, "algorithm", None)
        dataset = attrs.get("dataset") or getattr(self.instance, "dataset", None)
        params = attrs.get("params") or (self.instance.params if self.instance else {})
        seeds = attrs.get("seeds")
        if seeds is not None and not seeds:
            raise serializers.ValidationError("seeds 不能为空")
        if algorithm and dataset:
            compat_err = validate_compatibility(algorithm, dataset)
            if compat_err:
                raise serializers.ValidationError(compat_err)
            ds_err = validate_dataset_ready(dataset)
            if ds_err:
                raise serializers.ValidationError(ds_err)
        if algorithm:
            errors = validate_params(algorithm.params_schema, params or {})
            if errors:
                raise serializers.ValidationError("; ".join(errors))
        return attrs
