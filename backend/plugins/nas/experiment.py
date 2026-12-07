# -*- coding: utf-8 -*-
"""实验组: 多 seed 批量创建与统计"""
import statistics

from django.db.models import Avg, Count, Q

from nas.cli_actions import TaskActionError, submit_search
from nas.models import NasExperimentGroup, NasTask
from nas.validation import resolve_search_total_epochs, validate_compatibility, validate_dataset_ready, validate_params


def refresh_experiment_status(group):
    """根据子任务状态刷新实验组 status"""
    tasks = list(group.tasks.all())
    if not tasks:
        group.status = "pending"
        group.save(update_fields=["status"])
        return group.status

    statuses = [t.status for t in tasks]
    if any(s in ("pending", "running") for s in statuses):
        group.status = "running"
    elif all(s == "success" for s in statuses):
        group.status = "success"
    elif any(s == "success" for s in statuses):
        group.status = "partial"
    else:
        group.status = "failed"
    group.save(update_fields=["status"])
    return group.status


def batch_submit_experiment(group, *, dispatch=True):
    """
    按 seeds 批量创建并提交搜索任务。
    返回创建的任务列表。
    """
    if not group.algorithm.status:
        raise TaskActionError("该算法已停用")
    if not group.dataset.status:
        raise TaskActionError("该数据集已停用")
    compat_err = validate_compatibility(group.algorithm, group.dataset)
    if compat_err:
        raise TaskActionError(compat_err)
    ds_err = validate_dataset_ready(group.dataset)
    if ds_err:
        raise TaskActionError(ds_err)

    seeds = group.seeds or []
    if not seeds:
        raise TaskActionError("实验组 seeds 不能为空")

    base_params = dict(group.params or {})
    if group.algorithm.default_params:
        merged = dict(group.algorithm.default_params)
        merged.update(base_params)
        base_params = merged
    errors = validate_params(group.algorithm.params_schema, base_params)
    if errors:
        raise TaskActionError("; ".join(errors))

    created = []
    for seed in seeds:
        params = dict(base_params)
        params["seed"] = seed
        total_epochs = resolve_search_total_epochs(group.algorithm, params) or 0
        task = NasTask.objects.create(
            task_name=f"{group.name}-seed{seed}",
            algorithm=group.algorithm,
            dataset=group.dataset,
            params=params,
            retrain_params=dict(group.retrain_params or {}),
            experiment_group=group,
            seed=int(seed),
            total_epochs=total_epochs,
            status="pending",
            current_phase="search",
        )
        task, _mode = submit_search(task, dispatch=dispatch)
        created.append(task)

    group.status = "running"
    group.save(update_fields=["status"])
    return created


def summarize_experiment_group(group):
    """
    汇总实验组指标: 搜索/重训 acc 的 mean±std
    数据来源: NasTask / NasResult
    """
    tasks = group.tasks.select_related("result").all()
    search_accs = []
    eval_accs = []
    params_list = []
    flops_list = []
    per_task = []
    has_zero_cost = False

    for task in tasks:
        result = getattr(task, "result", None)
        # 零成本代理的 best_acc 是代理分数(非精度), 单独标记且不并入精度统计
        zero_cost = bool(result and result.is_zero_cost_score)
        has_zero_cost = has_zero_cost or zero_cost
        row = {
            "task_id": task.id,
            "task_name": task.task_name,
            "seed": task.seed,
            "status": task.status,
            "search_acc": result.best_acc if result else None,
            "search_acc_is_proxy": zero_cost,
            "eval_acc": result.eval_best_acc if result else None,
            "params_m": result.params_m if result else None,
            "flops_m": result.flops_m if result else None,
        }
        per_task.append(row)
        if result and result.best_acc is not None and not zero_cost:
            search_accs.append(float(result.best_acc))
        if result and result.eval_best_acc is not None:
            eval_accs.append(float(result.eval_best_acc))
        if result and result.params_m is not None:
            params_list.append(float(result.params_m))
        if result and result.flops_m is not None:
            flops_list.append(float(result.flops_m))

    def _stats(values):
        if not values:
            return None
        if len(values) == 1:
            return {"mean": round(values[0], 4), "std": 0.0, "n": 1}
        return {
            "mean": round(statistics.mean(values), 4),
            "std": round(statistics.stdev(values), 4),
            "n": len(values),
        }

    status_counts = {
        row["status"]: row["c"]
        for row in tasks.values("status").annotate(c=Count("id"))
    }
    return {
        "group_id": group.id,
        "group_name": group.name,
        "status": refresh_experiment_status(group),
        "task_count": tasks.count(),
        "status_counts": status_counts,
        "search_acc": _stats(search_accs),
        "search_acc_is_proxy": has_zero_cost,
        "eval_acc": _stats(eval_accs),
        "params_m": _stats(params_list),
        "flops_m": _stats(flops_list),
        "tasks": per_task,
    }
