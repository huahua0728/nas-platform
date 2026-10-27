# -*- coding: utf-8 -*-
"""多目标 Pareto 前沿: 统一最小化 (100/acc, params, flops)"""

DEFAULT_OBJECTIVES = ("acc", "params", "flops")


def acc_min_cost(acc):
    """准确率(%) 的倒数尺度, 越小表示精度越高"""
    acc = max(float(acc), 1e-6)
    return 100.0 / acc


def _resolve_acc(point):
    acc = point.get("eval_best_acc")
    if acc is None:
        acc = point.get("best_acc")
    return None if acc is None else float(acc)


def _cost_vector(point, objectives):
    acc = _resolve_acc(point)
    costs = []
    for obj in objectives:
        if obj == "acc":
            if acc is None:
                return None
            costs.append(acc_min_cost(acc))
        elif obj == "params":
            costs.append(float(point.get("params_m") or 0))
        else:
            costs.append(float(point.get("flops_m") or 0))
    return costs


def dominates_min(a, b):
    """a 是否 Pareto 支配 b (各目标均为最小化)"""
    strictly = False
    for x, y in zip(a, b):
        if x > y:
            return False
        if x < y:
            strictly = True
    return strictly


def compute_pareto_frontier(points, objectives=None):
    """
    输入: [{"task_id", "eval_best_acc", "params_m", "flops_m"}, ...]
    objectives: 参与判定的目标键, 默认 acc+params+flops
    返回: {"frontier": [...], "dominated": [...], "pareto_ids": list}
    """
    objs = tuple(objectives or DEFAULT_OBJECTIVES)
    enriched = []
    for item in points or []:
        costs = _cost_vector(item, objs)
        if costs is None:
            continue
        enriched.append({**item, "_costs": costs})

    frontier = []
    pareto_ids = set()
    for i, a in enumerate(enriched):
        dominated_by_other = False
        for j, b in enumerate(enriched):
            if i == j:
                continue
            if dominates_min(b["_costs"], a["_costs"]):
                dominated_by_other = True
                break
        if not dominated_by_other:
            frontier.append({k: v for k, v in a.items() if k != "_costs"})
            tid = a.get("task_id") or a.get("id")
            if tid is not None:
                pareto_ids.add(tid)

    dominated = [
        {k: v for k, v in item.items() if k != "_costs"}
        for item in enriched
        if (item.get("task_id") or item.get("id")) not in pareto_ids
    ]
    return {"frontier": frontier, "dominated": dominated, "pareto_ids": sorted(pareto_ids)}
