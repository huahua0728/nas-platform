# -*- coding: utf-8 -*-

RANDOM_SEARCH_PARAM_DEFAULTS = {
    "warmup_epochs": 2,
    "num_samples": 20,
    "init_channels": 8,
    "layers": 4,
    "learning_rate": 0.025,
    "momentum": 0.9,
    "weight_decay": 3e-4,
    "seed": 2,
    "device": "auto",
    "batch_size": 64,
}


def merge_random_search_params(params, algorithm=None):
    merged = dict(RANDOM_SEARCH_PARAM_DEFAULTS)
    if algorithm is not None:
        db_defaults = getattr(algorithm, "default_params", None) or {}
        if isinstance(db_defaults, dict):
            merged.update(db_defaults)
    merged.update(params or {})
    return merged


def rs_param(params, key, fallback=None, algorithm=None):
    params = merge_random_search_params(params, algorithm) if algorithm is not None else (params or {})
    val = params.get(key)
    if val is None or val == "":
        if key in RANDOM_SEARCH_PARAM_DEFAULTS:
            return RANDOM_SEARCH_PARAM_DEFAULTS[key]
        return fallback
    return val
