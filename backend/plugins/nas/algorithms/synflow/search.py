# -*- coding: utf-8 -*-
"""SynFlow 搜索: 随机采样候选架构, 用突触流守恒分数排序(完全无需数据)"""
from nas.algorithms.zero_cost import run_zero_cost_search, synflow_score


def run_search(task, params, callbacks):
    return run_zero_cost_search(
        task, params, callbacks,
        algorithm_code="synflow",
        score_name="SynFlow 分数",
        score_fn=synflow_score,
        needs_data=False,
    )