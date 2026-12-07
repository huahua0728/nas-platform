# -*- coding: utf-8 -*-
"""GraSP 搜索: 随机采样候选架构, 用单 batch Hessian-梯度积分数排序"""
from nas.algorithms.zero_cost import grasp_score, run_zero_cost_search


def run_search(task, params, callbacks):
    return run_zero_cost_search(
        task, params, callbacks,
        algorithm_code="grasp",
        score_name="GraSP 分数",
        score_fn=grasp_score,
        needs_data=True,
    )