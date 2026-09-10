# -*- coding: utf-8 -*-
"""NAS 平台操作审计: 写入/补全 OperationLog 业务字段"""

from dvadmin.system.models import OperationLog
from dvadmin.utils.request_util import get_request_user, get_request_ip, get_request_path, get_os, get_browser


def get_request_log_id(request):
    data = getattr(request, "request_data", None) or {}
    return data.get("log_id")


def snapshot_task_context(task, phase="search"):
    """从任务对象提取算法/数据集/关键参数快照"""
    if phase == "retrain":
        schema = task.algorithm.retrain_params_schema or {}
        params = task.retrain_params or {}
    else:
        schema = task.algorithm.params_schema or {}
        params = task.params or {}
    param_snapshot = {
        key: params.get(key)
        for key in schema
        if isinstance(schema.get(key), dict) and params.get(key) is not None
    }
    return {
        "task_id": task.id,
        "task_name": task.task_name,
        "algorithm": task.algorithm.name,
        "algorithm_code": task.algorithm.code,
        "dataset": task.dataset.name,
        "dataset_code": task.dataset.code,
        "phase": phase,
        "params": param_snapshot,
    }


def set_nas_audit(request, *, action_type, summary, success=True, error_msg=None, biz_context=None, task_id=None):
    """挂到 request 上, 由 ApiLoggingMiddleware 在写库后合并"""
    request.nas_audit = {
        "action_type": action_type,
        "summary": summary,
        "status": success,
        "error_msg": error_msg,
        "task_id": task_id or (biz_context or {}).get("task_id"),
        "biz_context": biz_context or {},
        "request_modular": "NAS平台",
    }


def audit_ok(request, action_type, summary, task=None, phase="search"):
    ctx = snapshot_task_context(task, phase) if task else {}
    set_nas_audit(
        request, action_type=action_type, summary=summary, success=True,
        biz_context=ctx, task_id=ctx.get("task_id"),
    )


def audit_fail(request, action_type, summary, error_msg, task=None, phase="search"):
    ctx = snapshot_task_context(task, phase) if task else {}
    set_nas_audit(
        request, action_type=action_type, summary=summary, success=False,
        error_msg=error_msg, biz_context=ctx, task_id=ctx.get("task_id"),
    )


def write_nas_operation_log(
    *,
    action_type,
    summary,
    success=True,
    error_msg=None,
    biz_context=None,
    task_id=None,
    creator=None,
    request=None,
):
    """直接写入一条操作日志(异步失败、GET 导出等无 middleware log_id 的场景)"""
    user = creator
    if request is not None:
        user = get_request_user(request)
    OperationLog.objects.create(
        creator=None if user is None or getattr(user, "is_anonymous", False) else user,
        dept_belong_id=getattr(user, "dept_id", None) if user else None,
        request_modular="NAS平台",
        request_path=get_request_path(request) if request else None,
        request_method=getattr(request, "method", None) if request else None,
        request_ip=get_request_ip(request) if request else None,
        request_os=get_os(request) if request else None,
        request_browser=get_browser(request) if request else None,
        action_type=action_type,
        summary=summary,
        status=success,
        error_msg=error_msg,
        task_id=task_id or (biz_context or {}).get("task_id"),
        biz_context=biz_context or {},
    )
