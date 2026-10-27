# -*- coding: utf-8 -*-
"""MnasNet 等多目标 RL-NAS 的 reward 计算"""


def compute_mnas_reward(
    valid_acc,
    params_m,
    flops_m,
    *,
    params_penalty=0.5,
    flops_penalty=0.5,
    target_params_m=1.0,
    target_flops_m=50.0,
):
    """
    MnasNet 风格复合 reward: 精度 - 参数量/FLOPs 惩罚。
    惩罚项按 target 归一化, 便于在不同数据集/网络规模下调节。
    """
    acc = float(valid_acc or 0.0)
    p = float(params_m or 0.0)
    f = float(flops_m or 0.0)
    target_p = max(float(target_params_m or 1.0), 0.01)
    target_f = max(float(target_flops_m or 50.0), 0.01)
    cost = (
        float(params_penalty) * (p / target_p)
        + float(flops_penalty) * (f / target_f)
    )
    return acc - cost


def compute_mnas_score(valid_acc, params_m, flops_m, **kwargs):
    """与 reward 相同, 用于搜索阶段最优架构选取"""
    return compute_mnas_reward(valid_acc, params_m, flops_m, **kwargs)
