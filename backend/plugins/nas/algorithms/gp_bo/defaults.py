# -*- coding: utf-8 -*-
"""GP-BO 搜索参数默认值(与 NasAlgorithm.default_params / 迁移 0048 一致)"""

GP_BO_PARAM_DEFAULTS = {
    "warmup_epochs": 2,
    "num_iterations": 20,
    "candidate_pool_size": 64,
    "xi": 0.01,
    "init_channels": 8,
    "layers": 4,
    "learning_rate": 0.025,
    "momentum": 0.9,
    "weight_decay": 3e-4,
    "seed": 2,
    "device": "auto",
    "batch_size": 64,
}


def merge_gp_bo_params(params, algorithm=None):
    """合并算法 DB 默认参数与任务提交参数(任务参数优先)"""
    merged = dict(GP_BO_PARAM_DEFAULTS)
    if algorithm is not None:
        db_defaults = getattr(algorithm, "default_params", None) or {}
        if isinstance(db_defaults, dict):
            merged.update(db_defaults)
    merged.update(params or {})
    return merged


def gp_bo_param(params, key, fallback=None, algorithm=None):
    """从 params 取值; 缺失时用 default_params / GP_BO_PARAM_DEFAULTS"""
    params = merge_gp_bo_params(params, algorithm) if algorithm is not None else (params or {})
    val = params.get(key)
    if val is None or val == "":
        if key in GP_BO_PARAM_DEFAULTS:
            return GP_BO_PARAM_DEFAULTS[key]
        return fallback
    return val