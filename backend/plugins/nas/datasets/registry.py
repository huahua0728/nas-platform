# -*- coding: utf-8 -*-
"""数据集 builder 注册表"""

SEARCH_BUILDERS = {}
EVAL_BUILDERS = {}


def register_dataset(code, search_builder=None, eval_builder=None):
    """注册数据集: search_builder 用于架构搜索, eval_builder 用于重训评估"""
    if search_builder:
        SEARCH_BUILDERS[code] = search_builder
    if eval_builder:
        EVAL_BUILDERS[code] = eval_builder


def list_supported_datasets():
    return sorted(set(SEARCH_BUILDERS.keys()) | set(EVAL_BUILDERS.keys()))
