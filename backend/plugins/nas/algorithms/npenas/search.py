# -*- coding: utf-8 -*-
"""
NPENAS 搜索主流程 — DARTS 搜索空间 + 超网参数共享评估

1. 预热: 在 DARTS 超网上训练共享权重 w (与 RSPS 相同)
2. 初始种群: 随机采样 population_size 个架构评估
3. 预测器引导进化: 每代用 MLP 集成预测器给种群打分, 按预测分数锦标赛选父代,
   交叉变异产生子代并真实评估, 精英保留维持种群规模 (NPENAS 核心思想)
"""
import time

import numpy as np

from nas.algorithms.protocol import TaskCancelled
from nas.algorithms.darts.eval_model import measure_derived_network
from nas.algorithms.darts.genotypes import genotype_to_dict
from nas.algorithms.genetic_algorithm.genotype_utils import (
    crossover_genotypes,
    mutate_genotype_ga,
)
from nas.algorithms.rsps.genotype_utils import sample_random_genotype
from nas.algorithms.supernet import evaluate_genotype, prepare_search, run_warmup
from nas.algorithms.surrogate import PredictorEnsemble, encode_genotype

from .defaults import merge_npenas_params, npenas_param


def _predict_tournament(preds, tournament_size, rng):
    """按预测分数做锦标赛选择, 返回父代下标"""
    idxs = rng.choice(len(preds), size=min(tournament_size, len(preds)), replace=False)
    return int(max(idxs, key=lambda i: preds[i]))


def run_search(task, params, callbacks):
    """
    NPENAS 搜索入口
    :return: dict(genotype, best_acc, best_epoch, params_m, flops_m, samples_evaluated, cycle_history)
    """
    algorithm = getattr(task, "algorithm", None)
    params = merge_npenas_params(params, algorithm)
    ctx = prepare_search(task, params, algorithm)
    device, rng, model = ctx["device"], ctx["rng"], ctx["model"]

    population_size = max(int(npenas_param(params, "population_size", 8, algorithm)), 2)
    num_generations = int(npenas_param(params, "num_generations", 20, algorithm))
    ensemble_size = int(npenas_param(params, "ensemble_size", 3, algorithm))
    tournament_size = max(int(npenas_param(params, "tournament_size", 3, algorithm)), 2)
    crossover_prob = float(npenas_param(params, "crossover_prob", 0.5, algorithm))
    mutation_prob = float(npenas_param(params, "mutation_prob", 0.3, algorithm))
    seed = int(npenas_param(params, "seed", 2, algorithm))
    steps, multiplier = model._steps, model._multiplier

    if hasattr(callbacks, "log"):
        callbacks.log(
            "NPENAS | 设备:%s | 预热:%s | 种群:%s | 进化:%s代 | 集成:%s | 通道:%s | 层数:%s",
            device, ctx["warmup_epochs"], population_size, num_generations, ensemble_size,
            params.get("init_channels"), params.get("layers"),
        )
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("超网已就绪, 开始预热训练")

    epoch_cursor = run_warmup(ctx, callbacks)

    history_g, history_x, history_y = [], [], []
    population = []
    best_genotype = None
    best_acc = 0.0
    best_epoch = 0
    cycle_history = []

    def _record(genotype, val_acc, valid_loss, phase, idx, extra=None):
        nonlocal epoch_cursor, best_genotype, best_acc, best_epoch
        epoch_cursor += 1
        code = encode_genotype(genotype, steps)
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
        return code

    # --- 初始种群 ---
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("预热完成, 评估初始种群")
    for i in range(population_size):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")
        genotype = sample_random_genotype(steps=steps, multiplier=multiplier, rng=rng)
        start = time.time()
        valid_loss, val_acc = evaluate_genotype(ctx, genotype, callbacks)
        code = _record(genotype, val_acc, valid_loss, "init", i + 1,
                       {"epoch_time_s": round(time.time() - start, 1)})
        population.append({"genotype": genotype, "val_acc": val_acc, "code": code})

    # --- 预测器引导进化 ---
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("初始种群完成, 开始预测器引导进化")
    for gen in range(num_generations):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")

        ensemble = PredictorEnsemble(num_members=ensemble_size, seed=seed).fit(
            np.stack(history_x), np.asarray(history_y),
        )
        pop_x = np.stack([p["code"] for p in population])
        preds, _std = ensemble.predict(pop_x)
        # 预测分数锦标赛选双亲, 替代真实精度选择以节省评估预算
        pa = population[_predict_tournament(preds, tournament_size, rng)]
        pb = population[_predict_tournament(preds, tournament_size, rng)]
        if rng.random() < crossover_prob:
            child = crossover_genotypes(pa["genotype"], pb["genotype"], rng)
        else:
            child = pa["genotype"]
        child = mutate_genotype_ga(
            child, rng, steps=steps, multiplier=multiplier, mutation_prob=mutation_prob,
        )
        child_pred = float(ensemble.predict(encode_genotype(child, steps)[None, :])[0][0])

        start = time.time()
        valid_loss, val_acc = evaluate_genotype(ctx, child, callbacks)
        code = _record(child, val_acc, valid_loss, "cycle", gen + 1, {
            "epoch_time_s": round(time.time() - start, 1),
            "pred_acc": round(child_pred, 2),
            "num_generations": num_generations,
        })
        population.append({"genotype": child, "val_acc": val_acc, "code": code})
        # 精英保留: 种群按真实精度截断到 population_size
        population = sorted(population, key=lambda p: p["val_acc"], reverse=True)[:population_size]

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
        "samples_evaluated": population_size + num_generations,
        "cycle_history": cycle_history,
    }