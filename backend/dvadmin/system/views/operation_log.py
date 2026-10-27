# -*- coding: utf-8 -*-

"""
@author: 李强
@contact: QQ:1206709430
@Created on: 2021/6/8 003 0:30
@Remark: 操作日志管理
"""

from rest_framework import serializers

from dvadmin.system.models import OperationLog
from dvadmin.system.operation_log_legacy import (
    action_type_label,
    build_biz_context,
    format_params_summary,
    infer_action_type,
    infer_error_msg,
    infer_path_meta,
    infer_summary,
)
from dvadmin.utils.serializers import CustomModelSerializer
from dvadmin.utils.viewset import CustomModelViewSet


class OperationLogSerializer(CustomModelSerializer):
    """
    日志-序列化器
    """

    action_type_label = serializers.SerializerMethodField(read_only=True)
    summary_text = serializers.SerializerMethodField(read_only=True)
    params_summary = serializers.SerializerMethodField(read_only=True)
    error_msg_display = serializers.SerializerMethodField(read_only=True)

    def _get_task(self, obj):
        cache = self.context.setdefault("_task_cache", {})
        task_id = obj.task_id
        if not task_id:
            _, inferred_task_id, _ = infer_path_meta(obj.request_path)
            task_id = inferred_task_id
        if not task_id or task_id in cache:
            return cache.get(task_id)
        try:
            from nas.models import NasTask
            cache[task_id] = NasTask.objects.filter(id=task_id).select_related("algorithm", "dataset").first()
        except Exception:
            cache[task_id] = None
        return cache.get(task_id)

    def get_action_type_label(self, obj):
        return action_type_label(infer_action_type(obj))

    def get_summary_text(self, obj):
        return infer_summary(obj, task=self._get_task(obj))

    def get_params_summary(self, obj):
        _, _, phase = infer_path_meta(obj.request_path)
        ctx = build_biz_context(obj, task=self._get_task(obj), phase=phase)
        return format_params_summary(ctx)

    def get_error_msg_display(self, obj):
        raw = infer_error_msg(obj)
        if not raw and getattr(obj, "error_msg", None):
            raw = str(obj.error_msg).strip() or None
        if not raw:
            return ""
        try:
            from nas.errors import humanize_error_msg

            return humanize_error_msg(raw, lang="zh")
        except Exception:
            return raw

    class Meta:
        model = OperationLog
        fields = "__all__"
        read_only_fields = ["id"]


class OperationLogCreateUpdateSerializer(CustomModelSerializer):
    """
    操作日志  创建/更新时的列化器
    """

    class Meta:
        model = OperationLog
        fields = '__all__'


class OperationLogViewSet(CustomModelViewSet):
    """
    操作日志接口
    list:查询
    create:新增
    update:修改
    retrieve:单例
    destroy:删除
    """
    queryset = OperationLog.objects.order_by('-create_datetime')
    serializer_class = OperationLogSerializer
    search_fields = [
        "summary", "action_type", "error_msg", "task_id", "request_path", "request_modular",
        "creator__name", "creator__username",
    ]
    # permission_classes = []
