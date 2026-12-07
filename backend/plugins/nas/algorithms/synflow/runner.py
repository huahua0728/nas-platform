# -*- coding: utf-8 -*-
"""SynFlow 算法运行器: 零成本突触流代理搜索"""
from nas.algorithms.zero_cost_runner import make_zero_cost_runner

run, run_retrain, render_artifacts = make_zero_cost_runner("synflow", "SynFlow", "SynFlow 分数")