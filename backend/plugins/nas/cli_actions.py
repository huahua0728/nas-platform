# -*- coding: utf-8 -*-
"""
NAS 任务 CLI / API 共用动作: 创建、提交搜索、提交重训
供 manage.py nas_submit / nas_reproduce 与 REST 视图复用
"""
import json
import os
import zipfile

from django.utils import timezone

from nas.algorithms.capabilities import algorithm_supports_phase, has_search_result
from nas.models import NasAlgorithm, NasDataset, NasMetric, NasResult, NasTask
from nas.services import dispatch_task
from nas.validation import (
    inherit_retrain_from_search,
    resolve_search_total_epochs,
    validate_compatibility,
    validate_dataset_ready,
    validate_params,
    validate_retrain_alignment,
)


class TaskActionError(Exception):
    """任务动作失败(参数/状态/兼容性问题)"""


def merge_search_params(task):
    """补全搜索参数默认值并校验, 返回 merged dict"""
    schema = task.algorithm.params_schema or {}
    merged = dict(task.params or {})
    for key, rule in schema.items():
        if not isinstance(rule, dict):
            continue
        if key not in merged and "default" in rule:
            merged[key] = rule["default"]
    errors = validate_params(schema, merged)
    if errors:
        raise TaskActionError("; ".join(errors))
    return merged


def merge_retrain_params(task, overrides=None):
    """补全重训参数默认值并校验, 返回 merged dict"""
    schema = task.algorithm.retrain_params_schema or {}
    merged = {
        key: rule.get("default")
        for key, rule in schema.items()
        if isinstance(rule, dict) and "default" in rule
    }
    merged.update(task.retrain_params or {})
    merged.update(overrides or {})
    merged = inherit_retrain_from_search(task.params, merged)
    errors = validate_params(schema, merged)
    align_errors = validate_retrain_alignment(task.params, merged)
    if align_errors:
        errors = (errors or []) + align_errors
    if errors:
        raise TaskActionError("; ".join(errors))
    return merged


def _ensure_task(task_or_id):
    if isinstance(task_or_id, NasTask):
        return NasTask.objects.filter(id=task_or_id.id).select_related("algorithm", "dataset").first()
    return NasTask.objects.filter(id=task_or_id).select_related("algorithm", "dataset").first()


def create_task_from_config(config, task_name=None):
    """
    从 config 字典创建任务(不提交)。
    config 字段: algorithm, dataset, search_params/params, retrain_params, task_name
    """
    algo_code = config.get("algorithm")
    ds_code = config.get("dataset")
    if not algo_code or not ds_code:
        raise TaskActionError("config 缺少 algorithm 或 dataset")

    algorithm = NasAlgorithm.objects.filter(code=algo_code, status=True).first()
    if not algorithm:
        raise TaskActionError(f"算法 [{algo_code}] 不存在或已停用")
    dataset = NasDataset.objects.filter(code=ds_code, status=True).first()
    if not dataset:
        raise TaskActionError(f"数据集 [{ds_code}] 不存在或已停用")

    compat_err = validate_compatibility(algorithm, dataset)
    if compat_err:
        raise TaskActionError(compat_err)
    ds_err = validate_dataset_ready(dataset)
    if ds_err:
        raise TaskActionError(ds_err)

    params = dict(config.get("search_params") or config.get("params") or {})
    if algorithm.default_params:
        merged = dict(algorithm.default_params)
        merged.update(params)
        params = merged
    param_errors = validate_params(algorithm.params_schema, params)
    if param_errors:
        raise TaskActionError("; ".join(param_errors))

    name = task_name or config.get("task_name") or f"{algorithm.name}-{dataset.name}-复现"
    total_epochs = resolve_search_total_epochs(algorithm, params) or 0
    retrain_params = dict(config.get("retrain_params") or {})

    task = NasTask.objects.create(
        task_name=name,
        algorithm=algorithm,
        dataset=dataset,
        params=params,
        retrain_params=retrain_params,
        total_epochs=total_epochs,
        status="pending",
        current_phase="search",
    )
    return task


def submit_search(task_or_id, *, dispatch=True):
    """提交架构搜索, 返回 (task, mode)"""
    task = _ensure_task(task_or_id)
    if not task:
        raise TaskActionError("任务不存在")
    if task.status == "running":
        raise TaskActionError("任务正在运行中, 请勿重复提交")
    if not task.algorithm.status:
        raise TaskActionError("该算法已停用")
    if not task.dataset.status:
        raise TaskActionError("该数据集已停用")

    compat_err = validate_compatibility(task.algorithm, task.dataset)
    if compat_err:
        raise TaskActionError(compat_err)
    ds_err = validate_dataset_ready(task.dataset)
    if ds_err:
        raise TaskActionError(ds_err)

    merged = merge_search_params(task)
    if merged != (task.params or {}):
        NasTask.objects.filter(id=task.id).update(params=merged)
        task.params = merged

    NasMetric.objects.filter(task_id=task.id).delete()
    NasResult.objects.filter(task_id=task.id).delete()
    search_epochs = resolve_search_total_epochs(task.algorithm, task.params) or int(task.total_epochs or 0)
    NasTask.objects.filter(id=task.id).update(
        status="pending",
        progress=0,
        current_epoch=0,
        current_phase="search",
        total_epochs=search_epochs,
        error_msg=None,
        started_time=None,
        finished_time=None,
        last_heartbeat_time=None,
        celery_task_id=None,
    )
    task.refresh_from_db()

    mode = None
    if dispatch:
        mode = dispatch_task(task)
    return task, mode


def submit_retrain(task_or_id, retrain_params=None, *, dispatch=True):
    """提交重训评估, 返回 (task, mode)"""
    task = _ensure_task(task_or_id)
    if not task:
        raise TaskActionError("任务不存在")
    if task.status in ("running", "pending"):
        raise TaskActionError("任务正在运行/排队中, 请勿重复提交")
    if not task.algorithm.status:
        raise TaskActionError("该算法已停用")
    if not algorithm_supports_phase(task.algorithm, "retrain"):
        raise TaskActionError("该算法不支持重训评估")

    result = NasResult.objects.filter(task_id=task.id).first()
    if not has_search_result(result):
        raise TaskActionError("该任务尚无搜索结果, 请先完成架构搜索")

    merged = merge_retrain_params(task, retrain_params)
    NasMetric.objects.filter(task_id=task.id, phase="retrain").delete()
    NasResult.objects.filter(task_id=task.id).update(
        eval_best_acc=None, eval_best_epoch=None, model_path=None,
    )
    NasTask.objects.filter(id=task.id).update(
        retrain_params=merged,
        status="pending",
        current_phase="retrain",
        total_epochs=int(merged.get("epochs") or 0),
        progress=0,
        current_epoch=0,
        error_msg=None,
        started_time=None,
        finished_time=None,
        last_heartbeat_time=None,
        celery_task_id=None,
    )
    task.refresh_from_db()
    task.retrain_params = merged

    mode = None
    if dispatch:
        mode = dispatch_task(task)
    return task, mode


def load_config_from_export_zip(zip_path):
    """从导出 ZIP 读取 config.json, 返回 (config_dict, folder_name)"""
    if not os.path.isfile(zip_path):
        raise TaskActionError(f"文件不存在: {zip_path}")
    with zipfile.ZipFile(zip_path, "r") as zf:
        config_name = None
        folder = None
        for name in zf.namelist():
            if name.endswith("/config.json"):
                config_name = name
                folder = name.rsplit("/", 1)[0]
                break
        if not config_name:
            raise TaskActionError("ZIP 中未找到 config.json")
        config = json.loads(zf.read(config_name).decode("utf-8"))
    return config, folder


def reproduce_from_export(zip_path, *, phase="search", task_name=None, dispatch=True):
    """
    从导出包复现任务。
    phase: search | retrain | both (both 仅提交搜索, 重训需搜索完成后手动或二次调用)
    """
    config, _folder = load_config_from_export_zip(zip_path)
    task = create_task_from_config(config, task_name=task_name)

    modes = {}
    if phase in ("search", "both"):
        task, mode = submit_search(task, dispatch=dispatch)
        modes["search"] = mode
    elif phase == "retrain":
        raise TaskActionError("复现重训需先有搜索结果; 请使用 --phase search 或 --phase both")

    if phase == "both" and dispatch:
        # both: 只创建并提交搜索; 重训在搜索成功后由用户/脚本再次 submit
        pass

    return task, modes
