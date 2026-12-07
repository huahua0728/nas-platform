# -*- coding: utf-8 -*-
"""
NSGA-II 搜索主流程 — 多目标(精度 vs 参数量) + DARTS 搜索空间 + 超网参数共享评估

1. 预热: 在 DARTS 超网上训练共享权重 w
2. 初始化种群: 随机采样 population_size 个 Genotype, 评估精度+参数量
3. 进化: 非支配排序 + 拥挤距离选择 → 交叉变异 → 评估 → 合并父代子代 → 精英保留
"""
import time

import numpy as np
import torch
import torch.backends.cudnn as cudnn
import torch.nn as nn

from nas.algorithms.protocol import TaskCancelled
from nas.algorithms.darts.eval_model import measure_derived_network
from nas.algorithms.darts.genotypes import genotype_to_dict
from nas.algorithms.darts.ops import Network
from nas.algorithms.darts.train import _resolve_device
from nas.algorithms.rsps.genotype_utils import sample_random_genotype
from nas.algorithms.rsps.search import (
    _infer_genotype,
    _resolve_valid_batches,
    _train_warmup_epoch,
    _weight_params,
)
from nas.algorithms.genetic_algorithm.genotype_utils import (
    crossover_genotypes,
    mutate_genotype_ga,
    tournament_select,
)
from nas.datasets import get_search_loaders

from .defaults import merge_nsga2_params, nsga2_param


def _fast_non_dominated_sort(objectives):
    """
    快速非支配排序
    objectives: list of (acc, params_m), acc 越大越好, params_m 越小越好
    返回 fronts: list of list of indices
    """
    n = len(objectives)
    domination_count = [0] * n
    dominated_set = [[] for _ in range(n)]
    fronts = [[]]

    for i in range(n):
        for j in range(i + 1, n):
            acc_i, par_i = objectives[i]
            acc_j, par_j = objectives[j]
            i_dom_j = (acc_i >= acc_j and par_i <= par_j) and (acc_i > acc_j or par_i < par_j)
            j_dom_i = (acc_j >= acc_i and par_j <= par_i) and (acc_j > acc_i or par_j < par_i)
            if i_dom_j:
                dominated_set[i].append(j)
                domination_count[j] += 1
            elif j_dom_i:
                dominated_set[j].append(i)
                domination_count[i] += 1

    for i in range(n):
        if domination_count[i] == 0:
            fronts[0].append(i)

    k = 0
    while k < len(fronts) and fronts[k]:
        next_front = []
        for i in fronts[k]:
            for j in dominated_set[i]:
                domination_count[j] -= 1
                if domination_count[j] == 0:
                    next_front.append(j)
        k += 1
        if next_front:
            fronts.append(next_front)

    return fronts


def _crowding_distance(objectives, front):
    """计算一个前沿内每个个体的拥挤距离"""
    n = len(front)
    if n <= 2:
        return [float("inf")] * n

    distances = [0.0] * n
    for obj_idx in range(2):
        sorted_indices = sorted(range(n), key=lambda x: objectives[front[x]][obj_idx])
        distances[sorted_indices[0]] = float("inf")
        distances[sorted_indices[-1]] = float("inf")
        obj_range = objectives[front[sorted_indices[-1]]][obj_idx] - objectives[front[sorted_indices[0]]][obj_idx]
        if obj_range == 0:
            continue
        for i in range(1, n - 1):
            distances[sorted_indices[i]] += (
                (objectives[front[sorted_indices[i + 1]]][obj_idx] -
                 objectives[front[sorted_indices[i - 1]]][obj_idx]) / obj_range
            )

    return distances


def _select_next_generation(population, objectives_list, population_size):
    """NSGA-II 环境选择: 非支配排序 + 拥挤距离, 选出 population_size 个"""
    fronts = _fast_non_dominated_sort(objectives_list)
    new_pop_indices = []

    for front in fronts:
        if len(new_pop_indices) + len(front) <= population_size:
            new_pop_indices.extend(front)
        else:
            remaining = population_size - len(new_pop_indices)
            cd = _crowding_distance(objectives_list, front)
            sorted_by_cd = sorted(range(len(front)), key=lambda x: cd[x], reverse=True)
            new_pop_indices.extend([front[i] for i in sorted_by_cd[:remaining]])
            break

    return new_pop_indices


def run_search(task, params, callbacks):
    """
    NSGA-II 搜索入口
    :return: dict(genotype, best_acc, best_epoch, params_m, flops_m, pareto_front, generation_history)
    """
    algorithm = getattr(task, "algorithm", None)
    params = merge_nsga2_params(params, algorithm)

    device = _resolve_device(params)
    if device.type == "cuda":
        cudnn.benchmark = True
        cudnn.enabled = True

    seed = int(nsga2_param(params, "seed", 2, algorithm))
    torch.manual_seed(seed)
    np.random.seed(seed)
    rng = np.random.default_rng(seed)

    warmup_epochs = int(nsga2_param(params, "warmup_epochs", 2, algorithm))
    population_size = int(nsga2_param(params, "population_size", 20, algorithm))
    num_generations = int(nsga2_param(params, "num_generations", 30, algorithm))
    tournament_size = int(nsga2_param(params, "tournament_size", 2, algorithm))
    crossover_prob = float(nsga2_param(params, "crossover_prob", 0.5, algorithm))
    mutation_prob = float(nsga2_param(params, "mutation_prob", 0.3, algorithm))
    init_channels = int(nsga2_param(params, "init_channels", 8, algorithm))
    layers = int(nsga2_param(params, "layers", 4, algorithm))
    learning_rate = float(nsga2_param(params, "learning_rate", 0.025, algorithm))
    momentum = float(nsga2_param(params, "momentum", 0.9, algorithm))
    weight_decay = float(nsga2_param(params, "weight_decay", 3e-4, algorithm))

    max_batches = params.get("max_batches")
    if max_batches is not None and max_batches != "":
        max_batches = int(max_batches)
    else:
        max_batches = None
    valid_max_batches = _resolve_valid_batches(params, algorithm)

    train_queue, valid_queue, in_channels = get_search_loaders(task.dataset, params)
    num_classes = task.dataset.num_classes if task.dataset else 10
    in_size = task.dataset.image_size if task.dataset else 32

    if hasattr(callbacks, "log"):
        callbacks.log(
            "NSGA-II | 设备:%s | 预热:%s | 种群:%s | 代数:%s | 目标:[精度↑, 参数量↓]",
            device, warmup_epochs, population_size, num_generations,
        )
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("正在构建 NSGA-II 超网...")

    criterion = nn.CrossEntropyLoss().to(device)
    model = Network(init_channels, num_classes, layers, criterion, in_channels=in_channels)
    model = model.to(device)
    optimizer = torch.optim.SGD(
        _weight_params(model), learning_rate, momentum=momentum, weight_decay=weight_decay,
    )
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
        optimizer, float(max(warmup_epochs, 1)), eta_min=0.001,
    )

    epoch_cursor = 0
    generation_history = []

    # --- 预热 ---
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("超网已就绪, 开始预热训练")

    for epoch in range(warmup_epochs):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")
        if hasattr(callbacks, "on_epoch_start"):
            callbacks.on_epoch_start(epoch + 1)

        lr = scheduler.get_last_lr()[0]
        start = time.time()
        train_loss, train_acc = _train_warmup_epoch(
            train_queue, model, optimizer, criterion, device, rng,
            callbacks=callbacks, max_batches=max_batches,
        )
        probe = sample_random_genotype(steps=model._steps, multiplier=model._multiplier, rng=rng)
        valid_loss, valid_acc = _infer_genotype(
            valid_queue, model, probe, criterion, device,
            max_batches=valid_max_batches, callbacks=callbacks,
        )
        scheduler.step()
        epoch_cursor += 1

        callbacks.on_epoch(epoch_cursor, {
            "train_loss": round(train_loss, 4),
            "train_acc": round(train_acc, 2),
            "val_loss": round(valid_loss, 4),
            "val_acc": round(valid_acc, 2),
            "extra": {
                "lr": lr,
                "epoch_time_s": round(time.time() - start, 1),
                "phase": "warmup",
                "genotype": genotype_to_dict(probe),
            },
        })

        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")

    def _evaluate_genotype(genotype):
        """评估单个架构, 返回 (val_acc, params_m)"""
        _, val_acc = _infer_genotype(
            valid_queue, model, genotype, criterion, device,
            max_batches=valid_max_batches, callbacks=callbacks,
        )
        try:
            stats = measure_derived_network(
                genotype, init_channels=init_channels, layers=layers,
                num_classes=num_classes, in_channels=in_channels, in_size=in_size,
            )
            params_m = stats["params_m"] or 0.0
        except Exception:
            params_m = 0.0
        return val_acc, params_m

    # --- 初始化种群 ---
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("预热完成, 初始化 NSGA-II 种群")

    population = []
    objectives_list = []

    for init_idx in range(population_size):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")

        genotype = sample_random_genotype(steps=model._steps, multiplier=model._multiplier, rng=rng)
        start = time.time()
        val_acc, params_m = _evaluate_genotype(genotype)
        epoch_cursor += 1
        population.append(genotype)
        objectives_list.append((val_acc, params_m))

        callbacks.on_epoch(epoch_cursor, {
            "train_loss": None,
            "train_acc": None,
            "val_loss": None,
            "val_acc": round(val_acc, 2),
            "extra": {
                "phase": "init",
                "init_idx": init_idx + 1,
                "population_size": population_size,
                "epoch_time_s": round(time.time() - start, 1),
                "genotype": genotype_to_dict(genotype),
                "params_m": round(params_m, 4),
                "objective": "accuracy↑, params↓",
            },
        })

    # --- NSGA-II 进化 ---
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("种群就绪, 开始 NSGA-II 多目标进化")

    best_acc = 0.0
    best_genotype = None
    best_epoch = 0

    for gen_idx in range(1, num_generations + 1):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")

        offspring_genotypes = []
        offspring_objectives = []

        for _ in range(population_size):
            parent_a = tournament_select(
                [{"genotype": g, "val_acc": o[0]} for g, o in zip(population, objectives_list)],
                tournament_size, rng,
            )
            parent_b = tournament_select(
                [{"genotype": g, "val_acc": o[0]} for g, o in zip(population, objectives_list)],
                tournament_size, rng,
            )

            if rng.random() < crossover_prob:
                child = crossover_genotypes(parent_a["genotype"], parent_b["genotype"], rng)
            else:
                child = parent_a["genotype"]

            child = mutate_genotype_ga(
                child, rng, steps=model._steps, multiplier=model._multiplier,
                mutation_prob=mutation_prob,
            )

            start = time.time()
            val_acc, params_m = _evaluate_genotype(child)
            epoch_cursor += 1
            offspring_genotypes.append(child)
            offspring_objectives.append((val_acc, params_m))

            if val_acc > best_acc:
                best_acc = val_acc
                best_genotype = child
                best_epoch = epoch_cursor

            callbacks.on_epoch(epoch_cursor, {
                "train_loss": None,
                "train_acc": None,
                "val_loss": None,
                "val_acc": round(val_acc, 2),
                "extra": {
                    "phase": "evolve",
                    "generation": gen_idx,
                    "num_generations": num_generations,
                    "epoch_time_s": round(time.time() - start, 1),
                    "genotype": genotype_to_dict(child),
                    "params_m": round(params_m, 4),
                    "objective": "accuracy↑, params↓",
                },
            })

        combined_pop = population + offspring_genotypes
        combined_obj = objectives_list + offspring_objectives
        selected = _select_next_generation(combined_pop, combined_obj, population_size)
        population = [combined_pop[i] for i in selected]
        objectives_list = [combined_obj[i] for i in selected]

        fronts = _fast_non_dominated_sort(objectives_list)
        pareto_front = []
        if fronts:
            for idx in fronts[0]:
                g = population[idx]
                acc, pm = objectives_list[idx]
                pareto_front.append({
                    "genotype": genotype_to_dict(g),
                    "val_acc": round(acc, 2),
                    "params_m": round(pm, 4),
                })

        pop_accs = [o[0] for o in objectives_list]
        pop_params = [o[1] for o in objectives_list]
        generation_history.append({
            "generation": gen_idx,
            "step": epoch_cursor,
            "pareto_size": len(pareto_front),
            "best_acc": round(best_acc, 2),
            "pop_mean_acc": round(np.mean(pop_accs), 2),
            "pop_mean_params": round(np.mean(pop_params), 4),
        })

    if best_genotype is None and population:
        best_idx = max(range(len(objectives_list)), key=lambda i: objectives_list[i][0])
        best_genotype = population[best_idx]
        best_acc = objectives_list[best_idx][0]

    final_stats = measure_derived_network(
        best_genotype, init_channels=init_channels, layers=layers,
        num_classes=num_classes, in_channels=in_channels, in_size=in_size,
    ) if best_genotype else {"params_m": None, "flops_m": None}

    final_pareto = []
    fronts = _fast_non_dominated_sort(objectives_list)
    if fronts:
        for idx in fronts[0]:
            g = population[idx]
            acc, pm = objectives_list[idx]
            try:
                s = measure_derived_network(
                    g, init_channels=init_channels, layers=layers,
                    num_classes=num_classes, in_channels=in_channels, in_size=in_size,
                )
                flops = s.get("flops_m")
            except Exception:
                flops = None
            final_pareto.append({
                "genotype": genotype_to_dict(g),
                "val_acc": round(acc, 2),
                "params_m": round(pm, 4),
                "flops_m": flops,
            })

    return {
        "genotype": best_genotype,
        "best_acc": round(best_acc, 2),
        "best_epoch": best_epoch,
        "params_m": final_stats.get("params_m"),
        "flops_m": final_stats.get("flops_m"),
        "population_size": population_size,
        "num_generations": num_generations,
        "pareto_front": final_pareto,
        "generation_history": generation_history,
    }
