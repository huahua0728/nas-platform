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
from nas.analysis.pareto import compute_pareto_frontier
from nas.cli_actions import TaskActionError
from nas.experiment import batch_submit_experiment, summarize_experiment_group
from nas.models import NasAlgorithm, NasDataset, NasExperimentGroup, NasMetric, NasResult, NasTask
from nas.serializers import (
    NasAlgorithmSerializer,
    NasDatasetSerializer,
    NasExperimentGroupSerializer,
    NasMetricSerializer,
    NasResultSerializer,
    NasTaskCreateSerializer,
    NasTaskSerializer,
)
from nas.algorithms.capabilities import (
    algorithm_has_feature,
    resolve_baseline_peer_code,
)
from nas.algorithms.registry import load_runner_module
from nas.export import build_task_export_zip
from nas.services import (
    get_platform_health,
    get_worker_status,
    recover_orphan_running_tasks,
    recover_zombie_tasks,
    revoke_celery_task,
)


def _safe_log_name(text):
    raw = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in str(text or "task"))
    return raw.strip("._") or "task"


def _task_duration_seconds(task):
    if not task.started_time or not task.finished_time:
        return None
    return round((task.finished_time - task.started_time).total_seconds(), 1)


def _task_baseline_row(task):
    if not task:
        return None
    from nas.algorithms.presets import infer_search_preset

    result = NasResult.objects.filter(task_id=task.id).first()
    return {
        "task_id": task.id,
        "task_name": task.task_name,
        "algorithm_code": getattr(task.algorithm, "code", None),
        "algorithm_name": getattr(task.algorithm, "name", None),
        "status": task.status,
        "search_preset": infer_search_preset(task.algorithm, task.params),
        "search_best_acc": getattr(result, "best_acc", None) if result else None,
        "search_best_epoch": getattr(result, "best_epoch", None) if result else None,
        "eval_best_acc": getattr(result, "eval_best_acc", None) if result else None,
        "params_m": getattr(result, "params_m", None) if result else None,
        "flops_m": getattr(result, "flops_m", None) if result else None,
        "duration_s": _task_duration_seconds(task),
        "finished_time": task.finished_time.isoformat() if task.finished_time else None,
    }


def _find_baseline_peer_task(task, peer_code):
    """优先匹配同数据集、同档位 preset 的成功对端任务, 否则取最近一条"""
    base_qs = NasTask.objects.filter(
        dataset_id=task.dataset_id,
        algorithm__code=peer_code,
        status="success",
    ).select_related("algorithm", "dataset")
    from nas.algorithms.presets import infer_search_preset

    current_preset = infer_search_preset(task.algorithm, task.params)
    if current_preset:
        for peer in base_qs.order_by("-finished_time")[:50]:
            if infer_search_preset(peer.algorithm, peer.params) == current_preset:
                return peer
    return base_qs.order_by("-finished_time").first()


def build_baseline_compare_data(task):
    """构建 baseline 对比响应体(供 API 与单元测试复用)"""
    peer_code = resolve_baseline_peer_code(task.algorithm)
    current_name = getattr(task.algorithm, "name", None) or getattr(task.algorithm, "code", None)
    if not peer_code:
        return {
            "supported": False,
            "message": "该算法未配置 baseline 对比对端 (capabilities.baseline_peers)",
            "current_algorithm_name": current_name,
            "current": _task_baseline_row(task),
        }
    peer_algo = NasAlgorithm.objects.filter(code=peer_code).first()
    peer_name = getattr(peer_algo, "name", None) or peer_code
    peer_task = _find_baseline_peer_task(task, peer_code)
    current_row = _task_baseline_row(task)
    peer_row = _task_baseline_row(peer_task)
    preset_matched = bool(
        peer_task
        and current_row.get("search_preset")
        and peer_row
        and current_row["search_preset"] == peer_row.get("search_preset")
    )
    fairness_note = (
        f"已对端匹配相同参数档位「{current_row.get('search_preset')}」, 对比更具可比性。"
        if preset_matched
        else (
            "对端任务按同数据集最近成功记录选取, 参数档位或超参可能不同, 对比仅供参考。"
            if peer_task
            else None
        )
    )
    return {
        "supported": True,
        "dataset_name": getattr(task.dataset, "name", None),
        "dataset_code": getattr(task.dataset, "code", None),
        "current_algorithm_name": current_name,
        "current_algorithm_code": getattr(task.algorithm, "code", None),
        "peer_algorithm_name": peer_name,
        "peer_algorithm_code": peer_code,
        "current": current_row,
        "peer": peer_row,
        "preset_matched": preset_matched,
        "fairness_note": fairness_note,
        "note": "search_best_acc 为搜索期验证集(超网/共享权重); eval_best_acc 为重训测试集(主结论)",
    }


class NasAlgorithmViewSet(CustomModelViewSet):
    """
    算法管理接口
    list:查询
    create:新增(自动生成 runner 脚手架)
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

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, request=request)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        data = dict(serializer.data)
        scaffold_meta = getattr(serializer, "_scaffold_meta", None)
        if scaffold_meta:
            data["scaffold_meta"] = scaffold_meta
        msg = "算法已创建, runner 脚手架已生成" if scaffold_meta and scaffold_meta.get("created_runner") else "新增成功"
        return DetailResponse(data=data, msg=msg)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial, request=request)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return DetailResponse(data=serializer.data, msg="更新成功")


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
    filterset_fields = ["status", "current_phase", "algorithm__code"]

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data, request=request)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        task = NasTask.objects.select_related("algorithm", "dataset").get(id=serializer.instance.id)
        audit_ok(request, "task_create", f"创建任务「{task.task_name}」", task=task, phase="search")
        return DetailResponse(data=serializer.data, msg="新增成功")

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial, request=request)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        task = NasTask.objects.select_related("algorithm", "dataset").get(id=instance.id)
        audit_ok(
            request, "task_update", f"更新任务「{task.task_name}」",
            task=task, phase=task.current_phase or "search",
        )
        return DetailResponse(data=serializer.data, msg="更新成功")

    def partial_update(self, request, *args, **kwargs):
        kwargs["partial"] = True
        return self.update(request, *args, **kwargs)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        task = NasTask.objects.select_related("algorithm", "dataset").filter(id=instance.id).first()
        task_name = task.task_name if task else f"#{instance.id}"
        phase = (task.current_phase if task else None) or "search"
        biz_context = snapshot_task_context(task, phase) if task else {"task_id": instance.id, "task_name": task_name}
        response = super().destroy(request, *args, **kwargs)
        set_nas_audit(
            request,
            action_type="task_delete",
            summary=f"删除任务「{task_name}」",
            biz_context=biz_context,
            task_id=instance.id,
        )
        return response

    @action(methods=["post"], detail=True)
    def submit(self, request, pk=None):
        """提交任务执行: 重置任务状态, 清理旧指标/结果, 后台线程启动训练"""
        task = NasTask.objects.filter(id=pk).select_related("algorithm", "dataset").first()
        if not task:
            audit_fail(request, "task_submit", f"提交架构搜索 #{pk}", "任务不存在")
            return ErrorResponse(msg="任务不存在")
        from nas.cli_actions import TaskActionError, submit_search

        try:
            task, mode = submit_search(task)
        except TaskActionError as exc:
            audit_fail(request, "task_submit", f"提交架构搜索「{task.task_name}」", str(exc), task=task)
            return ErrorResponse(msg=str(exc))
        audit_ok(request, "task_submit", f"提交架构搜索「{task.task_name}」", task=task, phase="search")
        return DetailResponse(msg="任务已提交", data={"id": task.id, "mode": mode})

    @action(methods=["post"], detail=True)
    def retrain(self, request, pk=None):
        """提交重训评估: 按搜索产出的架构从头训练, 以测试集精度评估架构真实质量"""
        task = NasTask.objects.filter(id=pk).select_related("algorithm", "dataset").first()
        if not task:
            audit_fail(request, "task_retrain", f"提交重训评估 #{pk}", "任务不存在", phase="retrain")
            return ErrorResponse(msg="任务不存在")
        from nas.cli_actions import TaskActionError, submit_retrain

        try:
            task, mode = submit_retrain(task, retrain_params=request.data.get("params"))
        except TaskActionError as exc:
            audit_fail(
                request, "task_retrain", f"提交重训评估「{task.task_name}」",
                str(exc), task=task, phase="retrain",
            )
            return ErrorResponse(msg=str(exc))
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
    def dashboard(self, request):
        """工作台概览: 任务统计 + 最近任务列表"""
        today_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
        qs = NasTask.objects.all()
        finished_qs = qs.filter(status__in=("success", "failed"))
        finished_count = finished_qs.count()
        success_count = finished_qs.filter(status="success").count()
        stats = {
            "total": qs.count(),
            "running": qs.filter(status="running").count(),
            "pending": qs.filter(status="pending").count(),
            "today_completed": qs.filter(status="success", finished_time__gte=today_start).count(),
            "today_failed": qs.filter(status="failed", finished_time__gte=today_start).count(),
            "success_rate": round(success_count / finished_count * 100, 1) if finished_count else None,
        }
        recent_qs = (
            qs.select_related("algorithm", "dataset")
            .prefetch_related("result")
            .order_by("-create_datetime")[:8]
        )
        recent_tasks = NasTaskSerializer(recent_qs, many=True, context={"request": request}).data
        active_qs = (
            qs.filter(status__in=("pending", "running"))
            .select_related("algorithm", "dataset")
            .prefetch_related("result")
            .order_by("-create_datetime")[:6]
        )
        active_tasks = NasTaskSerializer(active_qs, many=True, context={"request": request}).data
        best_task = None
        success_qs = (
            qs.filter(status="success")
            .select_related("algorithm", "dataset")
            .prefetch_related("result")
            .order_by("-finished_time")[:100]
        )

        def _task_score(task):
            result = getattr(task, "result", None)
            if result and result.eval_best_acc is not None:
                return (2, float(result.eval_best_acc))
            # 零成本代理分数(可达数千)不是精度, 不能参与最优任务评选
            if result and result.best_acc is not None and not result.is_zero_cost_score:
                return (1, float(result.best_acc))
            return (0, -1.0)

        best_obj = None
        best_score = (0, -1.0)
        for task in success_qs:
            score = _task_score(task)
            if score > best_score:
                best_obj = task
                best_score = score
        if best_obj and best_score[0] > 0:
            best_task = NasTaskSerializer(best_obj, context={"request": request}).data
        return DetailResponse(
            data={
                "stats": stats,
                "recent_tasks": recent_tasks,
                "active_tasks": active_tasks,
                "best_task": best_task,
            }
        )

    @action(methods=["get"], detail=False)
    def active(self, request):
        """活动任务(排队中+运行中)计数与 id 列表: 供前端按行增量更新列表"""
        ids = list(
            NasTask.objects.filter(status__in=["pending", "running"]).values_list("id", flat=True)
        )
        return DetailResponse(data={"count": len(ids), "ids": ids})

    @action(methods=["get"], detail=False)
    def worker_status(self, request):
        """Celery Worker / Redis / 队列状态, 供任务页提示排队原因"""
        return DetailResponse(data=get_worker_status())

    @action(methods=["get"], detail=False)
    def health(self, request):
        """平台健康检查: Redis/Worker/磁盘/PyTorch"""
        return DetailResponse(data=get_platform_health())

    @action(methods=["get"], detail=True)
    def download_log(self, request, pk=None):
        """下载完整训练日志文件"""
        task = NasTask.objects.filter(id=pk).first()
        if not task:
            return ErrorResponse(msg="任务不存在")
        if not task.log_path or not os.path.isfile(task.log_path):
            return ErrorResponse(msg="暂无日志文件(任务尚未开始或日志已清理)")
        with open(task.log_path, "rb") as f:
            payload = f.read()
        filename = f"nas-task-{task.id}-{_safe_log_name(task.task_name)}.log"
        resp = HttpResponse(payload, content_type="text/plain; charset=utf-8")
        resp["Content-Disposition"] = f"attachment; filename*=UTF-8''{quote(filename)}"
        return resp

    @action(methods=["get"], detail=True)
    def compare_baseline(self, request, pk=None):
        """
        同数据集 baseline 对比(按 capabilities.baseline_peers 取最近一条成功的对端任务)
        数据来源: NasTask / NasResult
        """
        task = NasTask.objects.filter(id=pk).select_related("algorithm", "dataset").first()
        if not task:
            return ErrorResponse(msg="任务不存在")
        return DetailResponse(data=build_baseline_compare_data(task))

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

    @action(methods=["post"], detail=False)
    def pareto_compare(self, request):
        """
        多任务 Pareto 前沿(最小化 100/acc, params, flops)
        入参: task_ids: [1,2,3]
        """
        raw_ids = request.data.get("task_ids") or []
        try:
            task_ids = [int(i) for i in raw_ids]
        except (TypeError, ValueError):
            return ErrorResponse(msg="task_ids 须为整数数组")
        if len(task_ids) < 2:
            return ErrorResponse(msg="请至少选择 2 个任务")

        tasks = NasTask.objects.filter(id__in=task_ids).select_related(
            "algorithm", "dataset", "result",
        )
        points = []
        for task in tasks:
            result = getattr(task, "result", None)
            points.append({
                "task_id": task.id,
                "task_name": task.task_name,
                "algorithm_name": getattr(task.algorithm, "name", None),
                "best_acc": result.best_acc if result else None,
                "eval_best_acc": result.eval_best_acc if result else None,
                "params_m": result.params_m if result else None,
                "flops_m": result.flops_m if result else None,
            })
        data = compute_pareto_frontier(points)
        return DetailResponse(data=data)


class NasExperimentGroupViewSet(CustomModelViewSet):
    """实验组: 多 seed 批量任务与汇总统计"""

    queryset = NasExperimentGroup.objects.all().select_related("algorithm", "dataset")
    serializer_class = NasExperimentGroupSerializer
    search_fields = ["name"]
    filterset_fields = ["status", "algorithm__code"]

    @action(methods=["post"], detail=True)
    def batch_submit(self, request, pk=None):
        """按 seeds 批量创建并提交搜索任务"""
        group = self.get_object()
        try:
            tasks = batch_submit_experiment(group)
        except TaskActionError as exc:
            return ErrorResponse(msg=str(exc))
        return DetailResponse(
            msg=f"已提交 {len(tasks)} 个任务",
            data={"group_id": group.id, "task_ids": [t.id for t in tasks]},
        )

    @action(methods=["get"], detail=True)
    def summary(self, request, pk=None):
        """实验组汇总: mean±std(数据来源 NasTask/NasResult)"""
        group = self.get_object()
        return DetailResponse(data=summarize_experiment_group(group))


class NasMetricViewSet(CustomModelViewSet):
    """
    训练指标接口: 主要供前端按任务查询训练曲线数据
    """

    queryset = NasMetric.objects.all()
    serializer_class = NasMetricSerializer
    extra_filter_class = []
    filterset_fields = ["task", "phase"]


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
        algo = result.task.algorithm
        if not algorithm_has_feature(algo, "arch_viz"):
            audit_fail(request, "render_arch", f"生成架构图(任务#{result.task_id})", "该算法不支持架构可视化", result.task)
            return ErrorResponse(msg="该算法不支持架构可视化")
        module = load_runner_module(algo)
        if module is None or not hasattr(module, "render_artifacts"):
            audit_fail(request, "render_arch", f"生成架构图(任务#{result.task_id})", "该算法未实现 render_artifacts", result.task)
            return ErrorResponse(msg="该算法未实现架构可视化(render_artifacts)")
        try:
            artifacts = module.render_artifacts(result.task_id, result) or {}
        except Exception as e:
            audit_fail(
                request, "render_arch", f"生成架构图(任务#{result.task_id})",
                f"架构图生成失败: {e}", result.task,
            )
            return ErrorResponse(msg=f"架构图生成失败: {e}")
        rel = artifacts.get("arch_image")
        if not rel:
            audit_fail(request, "render_arch", f"生成架构图(任务#{result.task_id})", "无可用架构数据", result.task)
            return ErrorResponse(msg="无可用架构数据, 无法生成架构图")
        merged_artifacts = dict(result.artifacts or {})
        merged_artifacts.update(artifacts)
        NasResult.objects.filter(id=pk).update(arch_image=rel, artifacts=merged_artifacts)
        audit_ok(request, "render_arch", f"生成架构图(任务#{result.task_id})", task=result.task)
        return DetailResponse(msg="架构图已生成", data={"id": result.id, "arch_image": rel})
