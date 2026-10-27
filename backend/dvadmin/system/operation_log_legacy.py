# -*- coding: utf-8 -*-
"""历史 OperationLog 字段推断(回填与 API 展示兜底)"""

import ast
import json
import re

ACTION_LABELS = {
    "task_create": "创建任务",
    "task_update": "更新任务",
    "task_delete": "删除任务",
    "task_submit": "提交搜索",
    "task_retrain": "提交重训",
    "task_cancel": "取消任务",
    "task_export": "导出结果",
    "task_failed": "训练失败",
    "task_recover": "恢复僵尸任务",
    "render_arch": "生成架构图",
    "login": "用户登录",
    "token": "获取令牌",
    "algorithm_manage": "算法管理",
    "dataset_manage": "数据集管理",
    "other": "系统操作",
}

_PATH_RULES = (
    (re.compile(r"/api/nas/task/(\d+)/submit/?$"), "task_submit", "search"),
    (re.compile(r"/api/nas/task/(\d+)/retrain/?$"), "task_retrain", "retrain"),
    (re.compile(r"/api/nas/task/(\d+)/cancel/?$"), "task_cancel", None),
    (re.compile(r"/api/nas/task/(\d+)/export/?$"), "task_export", None),
    (re.compile(r"/api/nas/task/recover/?$"), "task_recover", None),
    (re.compile(r"/api/nas/task/(\d+)/?$"), "task_update", None),
    (re.compile(r"/api/nas/task/?$"), "task_create", "search"),
    (re.compile(r"/api/nas/result/(\d+)/render_arch/?$"), "render_arch", None),
    (re.compile(r"/api/nas/algorithm/?"), "algorithm_manage", None),
    (re.compile(r"/api/nas/dataset/?"), "dataset_manage", None),
    (re.compile(r"/api/login/?"), "login", None),
    (re.compile(r"/api/token/?"), "token", None),
)


def _parse_body(raw):
    if not raw:
        return {}
    if isinstance(raw, dict):
        return raw
    try:
        return json.loads(raw)
    except (TypeError, ValueError, json.JSONDecodeError):
        return {}


def _parse_json_result(raw):
    if not raw:
        return {}
    if isinstance(raw, dict):
        return raw
    if not isinstance(raw, str):
        return {}
    text = raw.strip()
    if not text:
        return {}
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else {}
    except (TypeError, ValueError, json.JSONDecodeError):
        pass
    try:
        parsed = ast.literal_eval(text)
        return parsed if isinstance(parsed, dict) else {}
    except (ValueError, SyntaxError):
        return {}


def infer_path_meta(path):
    path = path or ""
    for pattern, action_type, phase in _PATH_RULES:
        match = pattern.search(path)
        if match:
            task_id = int(match.group(1)) if match.lastindex else None
            return action_type, task_id, phase
    return "other", None, None


def action_type_label(action_type):
    return ACTION_LABELS.get(action_type, action_type or "系统操作")


def _is_api_path_summary(summary):
    """历史兜底摘要形如「NAS任务 /api/nas/task/1/」, 需重新推断"""
    text = (summary or "").strip()
    return bool(text) and "/api/" in text


def format_error_msg(raw):
    """从 error_msg / json_result 提取可读 msg, 忽略 code"""
    if raw is None:
        return None
    if isinstance(raw, dict):
        msg = raw.get("msg")
        return msg if msg else None
    text = str(raw).strip()
    if not text:
        return None
    parsed = _parse_json_result(text)
    if parsed.get("msg"):
        return parsed["msg"]
    return text


def infer_error_msg(log):
    if getattr(log, "error_msg", None):
        formatted = format_error_msg(log.error_msg)
        if formatted:
            return formatted
    if not getattr(log, "status", True):
        return format_error_msg(getattr(log, "json_result", None))
    return None


def _params_from_body(body, phase):
    params = body.get("params") if isinstance(body.get("params"), dict) else {}
    if params:
        return params
    if phase == "search" and isinstance(body.get("params"), dict):
        return body["params"]
    keys = (
        "epochs", "batch_size", "learning_rate", "init_channels", "layers",
        "weight_decay", "first_order", "max_batches", "device", "auxiliary",
    )
    picked = {k: body[k] for k in keys if body.get(k) is not None}
    return picked


def build_biz_context(log, task=None, phase=None, task_id=None):
    if getattr(log, "biz_context", None) and log.biz_context:
        return log.biz_context

    body = _parse_body(getattr(log, "request_body", None))
    action_type, inferred_task_id, inferred_phase = infer_path_meta(getattr(log, "request_path", None))
    task_id = task_id or inferred_task_id
    phase = phase or inferred_phase or (getattr(task, "current_phase", None) if task else "search")

    ctx = {"phase": phase or "search", "params": _params_from_body(body, phase)}

    if task is not None:
        ctx.update({
            "task_id": task.id,
            "task_name": task.task_name,
            "algorithm": task.algorithm.name,
            "algorithm_code": task.algorithm.code,
            "dataset": task.dataset.name,
            "dataset_code": task.dataset.code,
        })
        schema = (
            task.algorithm.retrain_params_schema if phase == "retrain"
            else task.algorithm.params_schema
        ) or {}
        params = task.retrain_params if phase == "retrain" else task.params
        ctx["params"] = {
            key: (params or {}).get(key)
            for key in schema
            if isinstance(schema.get(key), dict) and (params or {}).get(key) is not None
        } or ctx["params"]
    else:
        if task_id:
            ctx["task_id"] = task_id
        if body.get("task_name"):
            ctx["task_name"] = body.get("task_name")
        if body.get("algorithm_name"):
            ctx["algorithm"] = body.get("algorithm_name")
        if body.get("dataset_name"):
            ctx["dataset"] = body.get("dataset_name")

    if action_type == "task_create" and not ctx.get("algorithm"):
        algo = body.get("algorithm")
        dataset = body.get("dataset")
        if algo is not None:
            ctx["algorithm_id"] = algo
        if dataset is not None:
            ctx["dataset_id"] = dataset

    return ctx


def infer_summary(log, task=None, action_type=None, task_id=None):
    existing = getattr(log, "summary", None)
    if existing and not _is_api_path_summary(existing):
        return existing
    if getattr(log, "request_msg", None):
        return log.request_msg

    action_type = action_type or getattr(log, "action_type", None) or infer_path_meta(getattr(log, "request_path", None))[0]
    _, inferred_task_id, _ = infer_path_meta(getattr(log, "request_path", None))
    task_id = task_id or inferred_task_id or (task.id if task else None)

    if task is not None:
        name = task.task_name
        if action_type == "task_create":
            return f"创建任务「{name}」"
        if action_type == "task_update":
            return f"更新任务「{name}」"
        if action_type == "task_delete":
            return f"删除任务「{name}」"
        if action_type == "task_submit":
            return f"提交架构搜索「{name}」"
        if action_type == "task_retrain":
            return f"提交重训评估「{name}」"
        if action_type == "task_cancel":
            return f"取消任务「{name}」"
        if action_type == "task_export":
            return f"导出任务「{name}」结果包"
        if action_type == "task_failed":
            return f"任务「{name}」训练失败"

    if action_type == "task_create":
        body = _parse_body(getattr(log, "request_body", None))
        task_name = body.get("task_name")
        return f"创建任务「{task_name}」" if task_name else "创建 NAS 任务"
    if action_type == "task_update":
        body = _parse_body(getattr(log, "request_body", None))
        task_name = body.get("task_name")
        if task_name:
            return f"更新任务「{task_name}」"
        if task_id:
            return f"更新任务 #{task_id}"
        return "更新 NAS 任务"
    if action_type == "task_delete":
        if task_id:
            return f"删除任务 #{task_id}"
        return "删除 NAS 任务"
    if action_type == "task_recover":
        return "恢复僵尸任务"
    if action_type == "login":
        return "用户登录"
    if action_type == "token":
        return "获取访问令牌"
    if action_type == "algorithm_manage":
        return "算法配置变更"
    if action_type == "dataset_manage":
        return "数据集配置变更"
    if task_id and action_type in ("task_submit", "task_retrain", "task_cancel", "task_export"):
        label = action_type_label(action_type)
        return f"{label} #{task_id}"

    return action_type_label(action_type)


def infer_action_type(log):
    if getattr(log, "action_type", None):
        return log.action_type
    return infer_path_meta(getattr(log, "request_path", None))[0]


def format_params_summary(ctx):
    if not ctx or not isinstance(ctx, dict):
        return ""
    params = ctx.get("params") or {}
    parts = [
        ctx.get("algorithm") and f"算法:{ctx['algorithm']}",
        ctx.get("dataset") and f"数据集:{ctx['dataset']}",
        ctx.get("phase") == "retrain" and "阶段:重训" or (ctx.get("phase") == "search" and "阶段:搜索" or ""),
        params.get("epochs") is not None and f"epochs={params['epochs']}",
        params.get("batch_size") is not None and f"bs={params['batch_size']}",
        params.get("learning_rate") is not None and f"lr={params['learning_rate']}",
        params.get("init_channels") is not None and f"channels={params['init_channels']}",
        params.get("layers") is not None and f"layers={params['layers']}",
    ]
    return " | ".join(p for p in parts if p)


def backfill_fields(log, task=None):
    action_type, task_id, phase = infer_path_meta(getattr(log, "request_path", None))
    if getattr(log, "action_type", None):
        action_type = log.action_type
    biz_context = build_biz_context(log, task=task, phase=phase, task_id=task_id)
    return {
        "action_type": action_type if action_type != "other" else log.action_type,
        "summary": infer_summary(log, task=task, action_type=action_type, task_id=task_id),
        "task_id": biz_context.get("task_id") or task_id,
        "biz_context": biz_context,
        "error_msg": infer_error_msg(log),
        "request_modular": log.request_modular or ("NAS平台" if "/nas/" in (log.request_path or "") else log.request_modular),
    }
