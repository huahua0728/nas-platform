# -*- coding: utf-8 -*-
"""
Gaussian Process BO 搜索主流程 — DARTS 搜索空间 + 超网参数共享评估

1. 预热: 在 DARTS 超网上训练共享权重 w (与 RSPS 相同)
2. BO 迭代: 用已评估架构拟合高斯过程代理, 在候选池(随机+最优个体变异)上
   最大化 EI 采集函数选出下一个架构, 共享权重评估后加入历史
"""
import time

import numpy as np

from nas.algorithms.protocol import TaskCancelled
from nas.algorithms.darts.eval_model import measure_derived_network
from nas.algorithms.darts.genotypes import genotype_to_dict
from nas.algorithms.genetic_algorithm.genotype_utils import mutate_genotype_ga
from nas.algorithms.rsps.genotype_utils import sample_random_genotype
from nas.algorithms.supernet import evaluate_genotype, prepare_search, run_warmup
from nas.algorithms.surrogate import (
    GaussianProcess,
    encode_genotype,
    expected_improvement,
)

from .defaults import gp_bo_param, merge_gp_bo_params


def _propose_candidate(history_g, history_x, history_y, seen, rng, steps, multiplier, pool_size, xi):
    """GP + EI 在候选池上选下一个评估架构; 无历史时退化为随机采样"""
    if not history_y:
        return sample_random_genotype(steps=steps, multiplier=multiplier, rng=rng), None

    gp = GaussianProcess().fit(np.stack(history_x), np.asarray(history_y))
    pool = []
    top_idx = np.argsort(history_y)[-3:]
    while len(pool) < pool_size:
        # 候选池一半随机探索, 一半由当前最优架构变异exploitation
        if len(pool) < pool_size // 2:
            pool.append(sample_random_genotype(steps=steps, multiplier=multiplier, rng=rng))
        else:
            parent = history_g[int(rng.choice(top_idx))]
            pool.append(mutate_genotype_ga(
                parent, rng, steps=steps, multiplier=multiplier, mutation_prob=0.5,
            ))

    pool_x = np.stack([encode_genotype(g, steps) for g in pool])
    mean, std = gp.predict(pool_x)
    ei = expected_improvement(mean, std, max(history_y), xi)
    for i, g in enumerate(pool):
        if encode_genotype(g, steps).tobytes() in seen:
            ei[i] = -np.inf
    idx = int(np.argmax(ei))
    score = float(ei[idx]) if np.isfinite(ei[idx]) else None
    return pool[idx], score


def run_search(task, params, callbacks):
    """
    GP-BO 搜索入口
    :return: dict(genotype, best_acc, best_epoch, params_m, flops_m, iterations_evaluated, bo_history)
    """
    algorithm = getattr(task, "algorithm", None)
    params = merge_gp_bo_params(params, algorithm)
    ctx = prepare_search(task, params, algorithm)
    device, rng, model = ctx["device"], ctx["rng"], ctx["model"]

    num_iterations = int(gp_bo_param(params, "num_iterations", 20, algorithm))
    pool_size = max(int(gp_bo_param(params, "candidate_pool_size", 64, algorithm)), 2)
    xi = float(gp_bo_param(params, "xi", 0.01, algorithm))
    steps, multiplier = model._steps, model._multiplier

    if hasattr(callbacks, "log"):
        callbacks.log(
            "GP-BO | 设备:%s | 预热:%s | BO迭代:%s | 候选池:%s | 通道:%s | 层数:%s",
            device, ctx["warmup_epochs"], num_iterations, pool_size,
            params.get("init_channels"), params.get("layers"),
        )
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("超网已就绪, 开始预热训练")

    epoch_cursor = run_warmup(ctx, callbacks)

    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("预热完成, 开始高斯过程贝叶斯优化迭代")

    history_g, history_x, history_y = [], [], []
    seen = set()
    best_genotype = None
    best_acc = 0.0
    best_epoch = 0
    bo_history = []

    for it in range(num_iterations):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")

        genotype, ei_score = _propose_candidate(
            history_g, history_x, history_y, seen, rng, steps, multiplier, pool_size, xi,
        )
        start = time.time()
        valid_loss, val_acc = evaluate_genotype(ctx, genotype, callbacks)
        epoch_cursor += 1

        code = encode_genotype(genotype, steps)
        seen.add(code.tobytes())
        history_g.append(genotype)
        history_x.append(code)
        history_y.append(val_acc)

        is_best = val_acc > best_acc
        bo_history.append({
            "sample": it + 1,
            "step": epoch_cursor,
            "val_acc": round(val_acc, 2),
            "is_best": is_best,
            "ei": ei_score,
        })
        if is_best:
            best_acc = val_acc
            best_genotype = genotype
            best_epoch = epoch_cursor

        callbacks.on_epoch(epoch_cursor, {
            "train_loss": None,
            "train_acc": None,
            "val_loss": round(valid_loss, 4),
            "val_acc": round(val_acc, 2),
            "extra": {
                "phase": "bo",
                "bo_idx": it + 1,
                "num_iterations": num_iterations,
                "epoch_time_s": round(time.time() - start, 1),
                "genotype": genotype_to_dict(genotype),
                "is_best": is_best,
                "ei": ei_score,
            },
        })

    if best_genotype is None:
        best_genotype = sample_random_genotype(steps=steps, multiplier=multiplier, rng=rng)

    in_size = task.dataset.image_size if task.dataset else 32
    try:
        stats = measure_derived_network(
            best_genotype,
            init_channels=int(params.get("init_channels", 8)),
            layers=int(params.get("layers", 4)),
            num_classes=ctx["num_classes"],
            in_channels=ctx["in_channels"],
            in_size=in_size,
        )
    except Exception as exc:
        stats = {"params_m": None, "flops_m": None}
        if hasattr(callbacks, "log"):
            callbacks.log("派生网络统计失败, 已跳过: %s", exc)

    return {
        "genotype": best_genotype,
        "best_acc": round(best_acc, 2),
        "best_epoch": best_epoch,
        "params_m": stats["params_m"],
        "flops_m": stats["flops_m"],
        "iterations_evaluated": num_iterations,
        "bo_history": bo_history,
    }