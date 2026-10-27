# -*- coding: utf-8 -*-
"""
NAS Runner 公共样板: 任务加载、阶段日志、取消/失败处理、重训 genotype 校验。
各算法 runner 保留搜索/重训核心逻辑, 复用本模块减少重复。
"""
import logging
import traceback

from django.db import close_old_connections
from django.utils import timezone

from nas.algorithms.protocol import TaskCallbacks
from nas.audit import snapshot_task_context, write_nas_operation_log
from nas.errors import humanize_error_msg
from nas.models import NasResult, NasTask
from nas.services import close_task_logger, mark_task_running, setup_task_logger

logger = logging.getLogger(__name__)


def log_task_failed(task, phase, error_msg):
    """搜索/重训失败时写入操作审计日志"""
    write_nas_operation_log(
        action_type="task_failed",
        summary=f"任务「{task.task_name}」{'重训' if phase == 'retrain' else '搜索'}失败",
        success=False,
        error_msg=error_msg,
        biz_context=snapshot_task_context(task, phase),
        creator=task.creator,
    )


def load_task(task_id):
    """加载任务; 子线程入口应先 close_old_connections"""
    close_old_connections()
    try:
        return NasTask.objects.select_related("algorithm", "dataset").get(id=task_id)
    except NasTask.DoesNotExist:
        return None


def task_runnable(task, allowed=("pending", "running")):
    return task is not None and task.status in allowed


def setup_phase_logger(task_id):
    task_logger, log_path = setup_task_logger(task_id)
    NasTask.objects.filter(id=task_id).update(log_path=log_path)
    return task_logger


_PARAMS_SUPPORTED = None


def _task_callbacks_supports_params():
    global _PARAMS_SUPPORTED
    if _PARAMS_SUPPORTED is None:
        import inspect

        _PARAMS_SUPPORTED = "params" in inspect.signature(TaskCallbacks.__init__).parameters
    return _PARAMS_SUPPORTED


def make_callbacks(task_id, total_epochs, task_logger, phase, params=None):
    kwargs = {"task_logger": task_logger, "phase": phase}
    if params is not None and _task_callbacks_supports_params():
        kwargs["params"] = params
    return TaskCallbacks(task_id, total_epochs, **kwargs)


def mark_cancelled(task_id, task_logger, log_label="任务"):
    NasTask.objects.filter(id=task_id).update(status="cancelled", finished_time=timezone.now())
    task_logger.info("========== %s已被取消 ==========", log_label)
    logger.info("NAS task %s cancelled", task_id)


def handle_task_cancelled(task_id, task_logger, log_label="任务"):
    """
    训练循环因 TaskCancelled 退出: 用户取消标 cancelled;
    若平台已将任务标 failed(如孤儿任务恢复), 保留 failed 与 error_msg。
    """
    status = NasTask.objects.filter(id=task_id).values_list("status", flat=True).first()
    if status in ("failed", "success"):
        task_logger.info(
            "========== %s已停止(平台状态:%s), 训练循环退出 ==========",
            log_label,
            "成功" if status == "success" else "失败",
        )
        logger.info("NAS task %s training loop stopped (already %s)", task_id, status)
        return
    mark_cancelled(task_id, task_logger, log_label=log_label)


def mark_success(task_id):
    NasTask.objects.filter(id=task_id).update(
        status="success", progress=100, finished_time=timezone.now(),
    )


def record_phase_exception(task_id, task, phase, exc, task_logger, log_prefix="NAS task"):
    """记录异常、更新任务失败状态并写审计日志"""
    logger.exception("%s %s %s failed", log_prefix, task_id, phase)
    if phase == "retrain":
        task_logger.error("重训执行失败: %s", exc)
    else:
        task_logger.error("任务执行失败: %s", exc)
    task_logger.error(traceback.format_exc())
    raw_error = f"{exc}\n{traceback.format_exc()}"[:2000]
    error_msg = humanize_error_msg(raw_error)
    NasTask.objects.filter(id=task_id).update(
        status="failed", error_msg=error_msg, finished_time=timezone.now(),
    )
    log_task_failed(task, phase, raw_error)
    return raw_error


def require_search_genotype(task_id, task, phase="retrain", missing_msg=None):
    """
    重训前校验搜索结果; 无 genotype 时将任务标为失败并返回 None。
    """
    result = NasResult.objects.filter(task_id=task_id).first()
    if result and result.genotype:
        return result
    error_msg = missing_msg or "无搜索出的架构(genotype), 请先完成架构搜索"
    NasTask.objects.filter(id=task_id).update(
        status="failed", error_msg=error_msg, finished_time=timezone.now(),
    )
    log_task_failed(task, phase, error_msg)
    return None


def cleanup_phase(task_id, callbacks):
    if callbacks:
        try:
            callbacks.close()
        except Exception:
            pass
    close_task_logger(task_id)
    close_old_connections()


def begin_phase(task_id, phase):
    """
    标记阶段开始; 返回 False 表示已取消应直接 return。
    """
    if mark_task_running(task_id, phase):
        return True
    return False
