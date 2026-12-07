# -*- coding: utf-8 -*-
"""NASWOT 算法运行器: 零成本激活模式代理搜索"""
from nas.algorithms.zero_cost_runner import make_zero_cost_runner

run, run_retrain, render_artifacts = make_zero_cost_runner("naswot", "NASWOT", "NASWOT 分数")