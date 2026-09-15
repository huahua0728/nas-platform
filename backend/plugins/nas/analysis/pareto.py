# -*- coding: utf-8 -*-
"""多目标 Pareto 前沿计算(Acc↑, Params↓, FLOPs↓)"""


def _metric_tuple(point):
    acc = point.get("eval_best_acc")
    if acc is None:
        acc = point.get("best_acc")
    params = point.get("params_m")
    flops = point.get("flops_m")
    if acc is None:
        return None
    return (float(acc), float(params or 0), float(flops or 0))


def dominates(a, b):
    """a 是否 Pareto 支配 b (准确率更高且 params/flops 不更差)"""
    acc_a, p_a, f_a = a
    acc_b, p_b, f_b = b
    better_or_equal = acc_a >= acc_b and p_a <= p_b and f_a <= f_b
    strictly_better = acc_a > acc_b or p_a < p_b or f_a < f_b
    return better_or_equal and strictly_better


def compute_pareto_frontier(points):
    """
    输入: [{"task_id", "task_name", "eval_best_acc", "params_m", "flops_m"}, ...]
    返回: {"frontier": [...], "dominated": [...], "pareto_ids": set}
    """
    enriched = []
    for item in points or []:
        metrics = _metric_tuple(item)
        if metrics is None:
            continue
        enriched.append({**item, "_metrics": metrics})

    frontier = []
    pareto_ids = set()
    for i, a in enumerate(enriched):
        dominated_by_other = False
        for j, b in enumerate(enriched):
            if i == j:
                continue
            if dominates(b["_metrics"], a["_metrics"]):
                dominated_by_other = True
                break
        if not dominated_by_other:
            frontier.append({k: v for k, v in a.items() if k != "_metrics"})
            tid = a.get("task_id") or a.get("id")
            if tid is not None:
                pareto_ids.add(tid)

    dominated = [
        {k: v for k, v in item.items() if k != "_metrics"}
        for item in enriched
        if (item.get("task_id") or item.get("id")) not in pareto_ids
    ]
    return {"frontier": frontier, "dominated": dominated, "pareto_ids": sorted(pareto_ids)}
