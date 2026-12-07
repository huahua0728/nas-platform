# -*- coding: utf-8 -*-
"""SNIP 搜索: 随机采样候选架构, 用单 batch 连接敏感度分数排序"""
from nas.algorithms.zero_cost import run_zero_cost_search, snip_score


def run_search(task, params, callbacks):
    return run_zero_cost_search(
        task, params, callbacks,
        algorithm_code="snip",
        score_name="SNIP 分数",
        score_fn=snip_score,
        needs_data=True,
    )