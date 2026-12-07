# -*- coding: utf-8 -*-
"""SNIP 算法运行器: 零成本连接敏感度代理搜索"""
from nas.algorithms.zero_cost_runner import make_zero_cost_runner

run, run_retrain, render_artifacts = make_zero_cost_runner("snip", "SNIP", "SNIP 分数")