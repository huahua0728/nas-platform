# -*- coding: utf-8 -*-
"""NASWOT 搜索: 随机采样候选架构, 用单 batch ReLU 激活核矩阵 logdet 排序"""
from nas.algorithms.zero_cost import naswot_score, run_zero_cost_search


def run_search(task, params, callbacks):
    return run_zero_cost_search(
        task, params, callbacks,
        algorithm_code="naswot",
        score_name="NASWOT 分数",
        score_fn=naswot_score,
        needs_data=True,
    )