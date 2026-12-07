# -*- coding: utf-8 -*-

NSGA2_PARAM_DEFAULTS = {
    "warmup_epochs": 2,
    "population_size": 20,
    "num_generations": 30,
    "tournament_size": 2,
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


def merge_nsga2_params(params, algorithm=None):
    merged = dict(NSGA2_PARAM_DEFAULTS)
    if algorithm is not None:
        db_defaults = getattr(algorithm, "default_params", None) or {}
        if isinstance(db_defaults, dict):
            merged.update(db_defaults)
    merged.update(params or {})
    return merged


def nsga2_param(params, key, fallback=None, algorithm=None):
    params = merge_nsga2_params(params, algorithm) if algorithm is not None else (params or {})
    val = params.get(key)
    if val is None or val == "":
        if key in NSGA2_PARAM_DEFAULTS:
            return NSGA2_PARAM_DEFAULTS[key]
        return fallback
    return val
