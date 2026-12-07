# -*- coding: utf-8 -*-
"""
BANANAS 搜索主流程 — DARTS 搜索空间 + 超网参数共享评估

1. 预热: 在 DARTS 超网上训练共享权重 w (与 RSPS 相同)
2. 初始集: 随机采样 num_init 个架构评估, 作为预测器训练数据
3. 采集优化: 每轮用 MLP 集成预测器拟合历史, 在候选池(随机+最优个体变异)上
   以预测均值最大化为采集函数选下一个架构评估 (BANANAS 的变异式采集优化)
"""
import time

import numpy as np

from nas.algorithms.protocol import TaskCancelled
from nas.algorithms.darts.eval_model import measure_derived_network
from nas.algorithms.darts.genotypes import genotype_to_dict
from nas.algorithms.genetic_algorithm.genotype_utils import mutate_genotype_ga
from nas.algorithms.rsps.genotype_utils import sample_random_genotype
from nas.algorithms.supernet import evaluate_genotype, prepare_search, run_warmup
from nas.algorithms.surrogate import PredictorEnsemble, encode_genotype

from .defaults import bananas_param, merge_bananas_params


def _propose_candidate(history_g, history_x, history_y, seen, rng, steps, multiplier,
                       pool_size, ensemble_size, mutation_prob, seed):
    """集成预测器均值作为采集函数, 在随机+变异候选池上贪心选点"""
    ensemble = PredictorEnsemble(num_members=ensemble_size, seed=seed).fit(
        np.stack(history_x), np.asarray(history_y),
    )
    pool = []
    top_idx = np.argsort(history_y)[-3:]
    while len(pool) < pool_size:
        # 一半随机候选保证探索, 一半由真实精度最优个体变异产生
        if len(pool) < pool_size // 2:
            pool.append(sample_random_genotype(steps=steps, multiplier=multiplier, rng=rng))
        else:
            parent = history_g[int(rng.choice(top_idx))]
            pool.append(mutate_genotype_ga(
                parent, rng, steps=steps, multiplier=multiplier, mutation_prob=mutation_prob,
            ))

    pool_x = np.stack([encode_genotype(g, steps) for g in pool])
    mean, _std = ensemble.predict(pool_x)
    for i, g in enumerate(pool):
        if encode_genotype(g, steps).tobytes() in seen:
            mean[i] = -np.inf
    idx = int(np.argmax(mean))
    score = float(mean[idx]) if np.isfinite(mean[idx]) else None
    return pool[idx], score


def run_search(task, params, callbacks):
    """
    BANANAS 搜索入口
    :return: dict(genotype, best_acc, best_epoch, params_m, flops_m, samples_evaluated, cycle_history)
    """
    algorithm = getattr(task, "algorithm", None)
    params = merge_bananas_params(params, algorithm)
    ctx = prepare_search(task, params, algorithm)
    device, rng, model = ctx["device"], ctx["rng"], ctx["model"]

    num_init = int(bananas_param(params, "num_init", 8, algorithm))
    num_iterations = int(bananas_param(params, "num_iterations", 20, algorithm))
    ensemble_size = int(bananas_param(params, "ensemble_size", 3, algorithm))
    pool_size = max(int(bananas_param(params, "acq_pool_size", 64, algorithm)), 2)
    mutation_prob = float(bananas_param(params, "mutation_prob", 0.5, algorithm))
    seed = int(bananas_param(params, "seed", 2, algorithm))
    steps, multiplier = model._steps, model._multiplier

    if hasattr(callbacks, "log"):
        callbacks.log(
            "BANANAS | 设备:%s | 预热:%s | 初始:%s | 采集迭代:%s | 集成:%s | 通道:%s | 层数:%s",
            device, ctx["warmup_epochs"], num_init, num_iterations, ensemble_size,
            params.get("init_channels"), params.get("layers"),
        )
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("超网已就绪, 开始预热训练")

    epoch_cursor = run_warmup(ctx, callbacks)

    history_g, history_x, history_y = [], [], []
    seen = set()
    best_genotype = None
    best_acc = 0.0
    best_epoch = 0
    cycle_history = []

    def _record(genotype, val_acc, valid_loss, phase, idx, extra=None):
        nonlocal epoch_cursor, best_genotype, best_acc, best_epoch
        epoch_cursor += 1
        code = encode_genotype(genotype, steps)
        seen.add(code.tobytes())
        history_g.append(genotype)
        history_x.append(code)
        history_y.append(val_acc)
        is_best = val_acc > best_acc
        entry = {
            "sample": idx,
            "step": epoch_cursor,
            "val_acc": round(val_acc, 2),
            "is_best": is_best,
        }
        entry.update(extra or {})
        cycle_history.append(entry)
        if is_best:
            best_acc = val_acc
            best_genotype = genotype
            best_epoch = epoch_cursor
        payload = {
            "phase": phase,
            "epoch_time_s": entry.get("epoch_time_s"),
            "genotype": genotype_to_dict(genotype),
            "is_best": is_best,
        }
        payload.update(extra or {})
        if phase == "init":
            payload["init_idx"] = idx
        else:
            payload["cycle_idx"] = idx
        callbacks.on_epoch(epoch_cursor, {
            "train_loss": None,
            "train_acc": None,
            "val_loss": round(valid_loss, 4),
            "val_acc": round(val_acc, 2),
            "extra": payload,
        })

    # --- 初始随机集: 预测器冷启动训练数据 ---
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("预热完成, 评估初始随机架构集")
    for i in range(num_init):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")
        genotype = sample_random_genotype(steps=steps, multiplier=multiplier, rng=rng)
        start = time.time()
        valid_loss, val_acc = evaluate_genotype(ctx, genotype, callbacks)
        _record(genotype, val_acc, valid_loss, "init", i + 1,
                {"epoch_time_s": round(time.time() - start, 1)})

    # --- 预测器引导的采集优化迭代 ---
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("初始集完成, 开始神经预测器采集优化")
    for it in range(num_iterations):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")
        genotype, pred_acc = _propose_candidate(
            history_g, history_x, history_y, seen, rng, steps, multiplier,
            pool_size, ensemble_size, mutation_prob, seed,
        )
        start = time.time()
        valid_loss, val_acc = evaluate_genotype(ctx, genotype, callbacks)
        _record(genotype, val_acc, valid_loss, "cycle", it + 1, {
            "epoch_time_s": round(time.time() - start, 1),
            "pred_acc": pred_acc,
            "num_iterations": num_iterations,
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
        "samples_evaluated": num_init + num_iterations,
        "cycle_history": cycle_history,
    }