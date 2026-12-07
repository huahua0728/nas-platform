# -*- coding: utf-8 -*-
"""GraSP 算法运行器: 零成本梯度流保持代理搜索"""
from nas.algorithms.zero_cost_runner import make_zero_cost_runner

run, run_retrain, render_artifacts = make_zero_cost_runner("grasp", "GraSP", "GraSP 分数")