# -*- coding: utf-8 -*-

MOEAD_PARAM_DEFAULTS = {
    "warmup_epochs": 2,
    "population_size": 20,
    "num_generations": 30,
    "neighborhood_size": 5,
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


def merge_moead_params(params, algorithm=None):
    merged = dict(MOEAD_PARAM_DEFAULTS)
    if algorithm is not None:
        db_defaults = getattr(algorithm, "default_params", None) or {}
        if isinstance(db_defaults, dict):
            merged.update(db_defaults)
    merged.update(params or {})
    return merged


def moead_param(params, key, fallback=None, algorithm=None):
    params = merge_moead_params(params, algorithm) if algorithm is not None else (params or {})
    val = params.get(key)
    if val is None or val == "":
        if key in MOEAD_PARAM_DEFAULTS:
            return MOEAD_PARAM_DEFAULTS[key]
        return fallback
    return val
