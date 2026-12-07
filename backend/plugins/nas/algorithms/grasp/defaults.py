# -*- coding: utf-8 -*-
from nas.algorithms.zero_cost import ZERO_COST_PARAM_DEFAULTS, merge_zero_cost_params

GRASP_PARAM_DEFAULTS = dict(ZERO_COST_PARAM_DEFAULTS)


def merge_grasp_params(params, algorithm=None):
    return merge_zero_cost_params(params, algorithm)