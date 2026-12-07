# -*- coding: utf-8 -*-
"""NPENAS 搜索参数默认值(与 NasAlgorithm.default_params / 迁移 0048 一致)"""

NPENAS_PARAM_DEFAULTS = {
    "warmup_epochs": 2,
    "population_size": 8,
    "num_generations": 20,
    "ensemble_size": 3,
    "tournament_size": 3,
    "crossover_prob": 0.5,
    "mutation_prob": 0.3,
    "init_channels": 8,
    "layers": 4,
    "learning_rate": 0.025,
    "momentum": 0.9,
    "weight_decay": 3e-4,
    "seed": 2,
    "device": "auto",
    "batch_size": 64,
}


def merge_npenas_params(params, algorithm=None):
    """合并算法 DB 默认参数与任务提交参数(任务参数优先)"""
    merged = dict(NPENAS_PARAM_DEFAULTS)
    if algorithm is not None:
        db_defaults = getattr(algorithm, "default_params", None) or {}
        if isinstance(db_defaults, dict):
            merged.update(db_defaults)
    merged.update(params or {})
    return merged


def npenas_param(params, key, fallback=None, algorithm=None):
    """从 params 取值; 缺失时用 default_params / NPENAS_PARAM_DEFAULTS"""
    params = merge_npenas_params(params, algorithm) if algorithm is not None else (params or {})
    val = params.get(key)
    if val is None or val == "":
        if key in NPENAS_PARAM_DEFAULTS:
            return NPENAS_PARAM_DEFAULTS[key]
        return fallback
    return val