# -*- coding: utf-8 -*-
"""
NAS算法平台-视图
"""
import os
from urllib.parse import quote

from django.http import HttpResponse
from django.utils import timezone
from rest_framework.decorators import action

from dvadmin.utils.json_response import DetailResponse, ErrorResponse
from dvadmin.utils.viewset import CustomModelViewSet

from nas.audit import audit_fail, audit_ok, set_nas_audit, snapshot_task_context, write_nas_operation_log
from nas.models import NasAlgorithm, NasDataset, NasMetric, NasResult, NasTask
from nas.serializers import (
    NasAlgorithmSerializer,
    NasDatasetSerializer,
    NasMetricSerializer,
    NasResultSerializer,
    NasTaskCreateSerializer,
    NasTaskSerializer,
)
from nas.algorithms.darts.visualize import render_task_arch_image
from nas.export import build_task_export_zip
from nas.services import (
    dispatch_task,
    get_worker_status,
    recover_orphan_running_tasks,
    recover_zombie_tasks,
    revoke_celery_task,
)
from nas.validation import validate_compatibility, validate_params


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

    queryset = NasTask.objects.all().select_related("algorithm", "dataset").prefetch_related("result")
    serializer_class = NasTaskSerializer
    create_serializer_class = NasTaskCreateSerializer
    extra_filter_class = []
    search_fields = ["task_name"]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, request=request)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        task = NasTask.objects.select_related("algorithm", "dataset").get(id=serializer.instance.id)
        audit_ok(request, "task_create", f"创建任务「{task.task_name}」", task=task, phase="search")
        return DetailResponse(data=serializer.data, msg="新增成功")

    @action(methods=["post"], detail=True)
    def submit(self, request, pk=None):
        """提交任务执行: 重置任务状态, 清理旧指标/结果, 后台线程启动训练"""
        task = NasTask.objects.filter(id=pk).select_related("algorithm", "dataset").first()
        if not task:
            audit_fail(request, "task_submit", f"提交架构搜索 #{pk}", "任务不存在")
            return ErrorResponse(msg="任务不存在")
        if task.status in ("running",):
            audit_fail(request, "task_submit", f"提交架构搜索「{task.task_name}」", "任务正在运行中, 请勿重复提交", task=task)
            return ErrorResponse(msg="任务正在运行中, 请勿重复提交")
        if not task.algorithm.status:
            audit_fail(request, "task_submit", f"提交架构搜索「{task.task_name}」", "该算法已停用", task=task)
            return ErrorResponse(msg="该算法已停用")
        if not task.dataset.status:
            audit_fail(request, "task_submit", f"提交架构搜索「{task.task_name}」", "该数据集已停用", task=task)
            return ErrorResponse(msg="该数据集已停用")
        compat_err = validate_compatibility(task.algorithm, task.dataset)
        if compat_err:
            audit_fail(request, "task_submit", f"提交架构搜索「{task.task_name}」", compat_err, task=task)
            return ErrorResponse(msg=compat_err)

        NasMetric.objects.filter(task_id=pk).delete()
        NasResult.objects.filter(task_id=pk).delete()
        search_epochs = int((task.params or {}).get("epochs") or task.total_epochs or 0)
        NasTask.objects.filter(id=pk).update(
            status="pending", progress=0, current_epoch=0, current_phase="search",
            total_epochs=search_epochs,
            error_msg=None, started_time=None, finished_time=None,
            last_heartbeat_time=None, celery_task_id=None,
        )

        mode = dispatch_task(task)
        audit_ok(request, "task_submit", f"提交架构搜索「{task.task_name}」", task=task, phase="search")
        return DetailResponse(msg="任务已提交", data={"id": task.id, "mode": mode})

    @action(methods=["post"], detail=True)
    def retrain(self, request, pk=None):
        """提交重训评估: 按搜索产出的架构从头训练, 以测试集精度评估架构真实质量"""
        task = NasTask.objects.filter(id=pk).select_related("algorithm", "dataset").first()
        if not task:
            audit_fail(request, "task_retrain", f"提交重训评估 #{pk}", "任务不存在", phase="retrain")
            return ErrorResponse(msg="任务不存在")
        if task.status in ("running", "pending"):
            audit_fail(
                request, "task_retrain", f"提交重训评估「{task.task_name}」",
                "任务正在运行/排队中, 请勿重复提交", task=task, phase="retrain",
            )
            return ErrorResponse(msg="任务正在运行/排队中, 请勿重复提交")
        if not task.algorithm.status:
            audit_fail(request, "task_retrain", f"提交重训评估「{task.task_name}」", "该算法已停用", task=task, phase="retrain")
            return ErrorResponse(msg="该算法已停用")
        result = NasResult.objects.filter(task_id=pk).first()
        if not result or not result.genotype:
            audit_fail(
                request, "task_retrain", f"提交重训评估「{task.task_name}」",
                "该任务尚无搜索出的架构(genotype), 请先完成架构搜索", task=task, phase="retrain",
            )
            return ErrorResponse(msg="该任务尚无搜索出的架构(genotype), 请先完成架构搜索")

        schema = task.algorithm.retrain_params_schema or {}
        merged = {
            key: rule.get("default")
            for key, rule in schema.items()
            if isinstance(rule, dict) and "default" in rule
        }
        merged.update(request.data.get("params") or {})
        errors = validate_params(schema, merged)
        if errors:
            err = "; ".join(errors)
            audit_fail(request, "task_retrain", f"提交重训评估「{task.task_name}」", err, task=task, phase="retrain")
            return ErrorResponse(msg=err)

        NasMetric.objects.filter(task_id=pk, phase="retrain").delete()
        NasResult.objects.filter(task_id=pk).update(
            eval_best_acc=None, eval_best_epoch=None, model_path=None,
        )
        NasTask.objects.filter(id=pk).update(
            retrain_params=merged, status="pending", current_phase="retrain",
            total_epochs=int(merged.get("epochs") or 0),
            progress=0, current_epoch=0, error_msg=None,
            started_time=None, finished_time=None,
            last_heartbeat_time=None, celery_task_id=None,
        )
        task.retrain_params = merged

        mode = dispatch_task(task)
        audit_ok(request, "task_retrain", f"提交重训评估「{task.task_name}」", task=task, phase="retrain")
        return DetailResponse(msg="重训任务已提交", data={"id": task.id, "mode": mode})

    @action(methods=["post"], detail=True)
    def cancel(self, request, pk=None):
        """取消任务: 训练循环每轮检查状态, 发现cancelled后自行退出"""
        task = NasTask.objects.filter(id=pk).select_related("algorithm", "dataset").first()
        if not task:
            audit_fail(request, "task_cancel", f"取消任务 #{pk}", "任务不存在")
            return ErrorResponse(msg="任务不存在")
        if task.status not in ("pending", "running"):
            msg = f"任务状态为[{task.get_status_display()}], 无法取消"
            audit_fail(request, "task_cancel", f"取消任务「{task.task_name}」", msg, task=task, phase=task.current_phase)
            return ErrorResponse(msg=msg)
        celery_id = task.celery_task_id
        NasTask.objects.filter(id=pk).update(status="cancelled", finished_time=timezone.now())
        revoke_celery_task(celery_id)
        audit_ok(request, "task_cancel", f"取消任务「{task.task_name}」", task=task, phase=task.current_phase)
        return DetailResponse(msg="任务已取消", data={"id": task.id})

    @action(methods=["post"], detail=False)
    def recover(self, request):
        """手动恢复僵尸任务: 将心跳超时的运行中任务标记为失败(服务异常重启后可用)"""
        count = recover_zombie_tasks() + recover_orphan_running_tasks()
        set_nas_audit(
            request, action_type="task_recover", summary=f"恢复僵尸任务 {count} 个",
            success=True, biz_context={"recovered_count": count},
        )
        return DetailResponse(msg=f"已恢复{count}个僵尸任务", data={"count": count})

    @action(methods=["get"], detail=True)
    def logs(self, request, pk=None):
        """
        增量读取任务训练日志(前端轮询实现实时滚动)
        入参: offset 上次读取的字节偏移(默认0)
        返回: content 新增内容 / offset 新偏移 / finished 任务是否已结束
        """
        task = NasTask.objects.filter(id=pk).first()
        if not task:
            return ErrorResponse(msg="任务不存在")
        try:
            offset = max(int(request.query_params.get("offset", 0) or 0), 0)
        except (TypeError, ValueError):
            offset = 0
        content, new_offset = "", offset
        if task.log_path and os.path.exists(task.log_path):
            with open(task.log_path, "rb") as f:
                f.seek(offset)
                data = f.read()
                new_offset = f.tell()
            content = data.decode("utf-8", errors="replace")
        finished = task.status in ("success", "failed", "cancelled")
        return DetailResponse(data={
            "content": content, "offset": new_offset,
            "finished": finished, "status": task.status,
        })

    @action(methods=["get"], detail=False)
    def active(self, request):
        """活动任务计数(排队中+运行中): 供前端判断是否需要自动刷新列表"""
        count = NasTask.objects.filter(status__in=["pending", "running"]).count()
        return DetailResponse(data={"count": count})

    @action(methods=["get"], detail=False)
    def worker_status(self, request):
        """Celery Worker / Redis / 队列状态, 供任务页提示排队原因"""
        return DetailResponse(data=get_worker_status())

    @action(methods=["get"], detail=True)
    def export(self, request, pk=None):
        """打包下载: genotype / 架构图 / 搜索与重训曲线"""
        task = NasTask.objects.filter(id=pk).select_related("algorithm", "dataset").first()
        if not task:
            return ErrorResponse(msg="任务不存在")
        payload, filename = build_task_export_zip(task)
        if not payload:
            write_nas_operation_log(
                request=request, action_type="task_export",
                summary=f"导出任务「{task.task_name}」结果包", success=False,
                error_msg="暂无可导出内容(还没有指标或搜索结果)",
                biz_context=snapshot_task_context(task, task.current_phase),
            )
            return ErrorResponse(msg="暂无可导出内容(还没有指标或搜索结果)")
        write_nas_operation_log(
            request=request, action_type="task_export",
            summary=f"导出任务「{task.task_name}」结果包", success=True,
            biz_context=snapshot_task_context(task, task.current_phase),
        )
        resp = HttpResponse(payload, content_type="application/zip")
        resp["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(filename)}"
        return resp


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

    @action(methods=["post"], detail=True)
    def render_arch(self, request, pk=None):
        """(重新)生成架构可视化图: 从已存genotype渲染, 供历史任务补图"""
        result = NasResult.objects.filter(id=pk).select_related("task__algorithm", "task__dataset").first()
        if not result:
            audit_fail(request, "render_arch", f"生成架构图 #{pk}", "结果不存在")
            return ErrorResponse(msg="结果不存在")
        if not result.genotype:
            audit_fail(request, "render_arch", f"生成架构图(任务#{result.task_id})", "该结果无架构(genotype)信息", result.task)
            return ErrorResponse(msg="该结果无架构(genotype)信息")
        try:
            rel = render_task_arch_image(result.task_id, result.genotype)
        except Exception as e:
            audit_fail(
                request, "render_arch", f"生成架构图(任务#{result.task_id})",
                f"架构图生成失败: {e}", result.task,
            )
            return ErrorResponse(msg=f"架构图生成失败: {e}")
        NasResult.objects.filter(id=pk).update(arch_image=rel)
        audit_ok(request, "render_arch", f"生成架构图(任务#{result.task_id})", task=result.task)
        return DetailResponse(msg="架构图已生成", data={"id": result.id, "arch_image": rel})
