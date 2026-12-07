# -*- coding: utf-8 -*-
from nas.algorithms.zero_cost import ZERO_COST_PARAM_DEFAULTS, merge_zero_cost_params

SYNFLOW_PARAM_DEFAULTS = dict(ZERO_COST_PARAM_DEFAULTS)


def merge_synflow_params(params, algorithm=None):
    return merge_zero_cost_params(params, algorithm)