# -*- coding: utf-8 -*-
"""
NAS算法调度: 按 NasAlgorithm.entry 分发到对应 runner
新增算法: 实现 runner.py 并在 DB 写入 entry(或开发期加入 ALGORITHM_MODULES)
"""
import importlib
import logging

from django.db import close_old_connections
from django.utils import timezone

from nas.algorithms.capabilities import algorithm_supports_phase
from nas.algorithms.registry import load_runner_module, resolve_runner_module
from nas.errors import humanize_error_msg
from nas.models import NasTask

logger = logging.getLogger(__name__)


def execute(task_id):
    """
    任务执行总入口(在后台线程/Celery中调用)
    1. 刷新数据库连接(子线程连接可能失效)
    2. 按 algorithm.entry 找到 runner 并按 current_phase 分发
    """
    close_old_connections()
    try:
        task = NasTask.objects.select_related("algorithm", "dataset").get(id=task_id)
    except NasTask.DoesNotExist:
        return

    if task.status == "cancelled":
        return

    module_path = resolve_runner_module(task.algorithm)
    if not module_path:
        NasTask.objects.filter(id=task_id).update(
            status="failed", error_msg=f"算法 [{task.algorithm.code}] 未配置入口(entry)"
        )
        return

    module = load_runner_module(task.algorithm)
    if module is None:
        NasTask.objects.filter(id=task_id).update(
            status="failed", error_msg=f"算法 [{task.algorithm.code}] 模块加载失败: {module_path}"
        )
        return

    phase = task.current_phase or "search"
    if phase == "retrain":
        if not algorithm_supports_phase(task.algorithm, "retrain"):
            NasTask.objects.filter(id=task_id).update(
                status="failed", error_msg=f"算法 [{task.algorithm.code}] 不支持重训评估阶段"
            )
            return
        if not hasattr(module, "run_retrain"):
            NasTask.objects.filter(id=task_id).update(
                status="failed", error_msg=f"算法 [{task.algorithm.code}] 未实现 run_retrain(task_id)"
            )
            return
        try:
            module.run_retrain(task_id)
        except Exception as exc:
            logger.exception("NAS retrain 未捕获异常 task_id=%s", task_id)
            NasTask.objects.filter(id=task_id).update(
                status="failed",
                error_msg=humanize_error_msg(str(exc)),
                finished_time=timezone.now(),
            )
    else:
        if not hasattr(module, "run"):
            NasTask.objects.filter(id=task_id).update(
                status="failed", error_msg=f"算法 [{task.algorithm.code}] 未实现 run(task_id)"
            )
            return
        try:
            module.run(task_id)
        except Exception as exc:
            logger.exception("NAS search 未捕获异常 task_id=%s", task_id)
            NasTask.objects.filter(id=task_id).update(
                status="failed",
                error_msg=humanize_error_msg(str(exc)),
                finished_time=timezone.now(),
            )
