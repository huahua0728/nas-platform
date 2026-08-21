# -*- coding: utf-8 -*-
"""
NAS算法平台-视图
"""
import threading

from django.utils import timezone
from rest_framework.decorators import action

from dvadmin.utils.json_response import DetailResponse, ErrorResponse
from dvadmin.utils.viewset import CustomModelViewSet

from nas.algorithms import execute as execute_task
from nas.models import NasAlgorithm, NasDataset, NasMetric, NasResult, NasTask
from nas.serializers import (
    NasAlgorithmSerializer,
    NasDatasetSerializer,
    NasMetricSerializer,
    NasResultSerializer,
    NasTaskCreateSerializer,
    NasTaskSerializer,
)


class NasAlgorithmViewSet(CustomModelViewSet):
    """
    算法管理接口
    list:查询
    create:新增
    update:修改
    retrieve:单例
    destroy:删除
    """

    queryset = NasAlgorithm.objects.all()
    serializer_class = NasAlgorithmSerializer
    create_serializer_class = NasAlgorithmSerializer
    update_serializer_class = NasAlgorithmSerializer
    extra_filter_class = []
    search_fields = ["name", "code"]


class NasDatasetViewSet(CustomModelViewSet):
    """
    数据集管理接口
    list:查询
    create:新增
    update:修改
    retrieve:单例
    destroy:删除
    """

    queryset = NasDataset.objects.all()
    serializer_class = NasDatasetSerializer
    create_serializer_class = NasDatasetSerializer
    update_serializer_class = NasDatasetSerializer
    extra_filter_class = []
    search_fields = ["name", "code"]


class NasTaskViewSet(CustomModelViewSet):
    """
    任务管理接口(历史记录)
    list:查询
    create:新增(创建训练任务)
    update:修改
    retrieve:单例
    destroy:删除
    """

    queryset = NasTask.objects.all().select_related("algorithm", "dataset")
    serializer_class = NasTaskSerializer
    create_serializer_class = NasTaskCreateSerializer
    extra_filter_class = []
    search_fields = ["task_name"]

    @action(methods=["post"], detail=True)
    def submit(self, request, pk=None):
        """提交任务执行: 重置任务状态, 清理旧指标/结果, 后台线程启动训练"""
        task = NasTask.objects.filter(id=pk).first()
        if not task:
            return ErrorResponse(msg="任务不存在")
        if task.status in ("running",):
            return ErrorResponse(msg="任务正在运行中, 请勿重复提交")
        if not task.algorithm.status:
            return ErrorResponse(msg="该算法已停用")

        # 重置任务状态并清理历史运行数据(重跑场景)
        NasMetric.objects.filter(task_id=pk).delete()
        NasResult.objects.filter(task_id=pk).delete()
        NasTask.objects.filter(id=pk).update(
            status="pending", progress=0, current_epoch=0,
            error_msg=None, started_time=None, finished_time=None,
        )

        # 先用后台线程跑通, 后续可切换为Celery异步任务
        thread = threading.Thread(target=execute_task, args=(task.id,), daemon=True)
        thread.start()
        return DetailResponse(msg="任务已提交", data={"id": task.id})

    @action(methods=["post"], detail=True)
    def cancel(self, request, pk=None):
        """取消任务: 训练循环每轮检查状态, 发现cancelled后自行退出"""
        task = NasTask.objects.filter(id=pk).first()
        if not task:
            return ErrorResponse(msg="任务不存在")
        if task.status not in ("pending", "running"):
            return ErrorResponse(msg=f"任务状态为[{task.get_status_display()}], 无法取消")
        NasTask.objects.filter(id=pk).update(status="cancelled", finished_time=timezone.now())
        return DetailResponse(msg="任务已取消", data={"id": task.id})


class NasMetricViewSet(CustomModelViewSet):
    """
    训练指标接口: 主要供前端按任务查询训练曲线数据
    """

    queryset = NasMetric.objects.all()
    serializer_class = NasMetricSerializer
    extra_filter_class = []


class NasResultViewSet(CustomModelViewSet):
    """
    搜索结果接口
    """

    queryset = NasResult.objects.all().select_related("task")
    serializer_class = NasResultSerializer
    extra_filter_class = []
