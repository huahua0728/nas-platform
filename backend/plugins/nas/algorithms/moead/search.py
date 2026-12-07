# -*- coding: utf-8 -*-
"""
MOEA/D 搜索主流程 — 基于分解的多目标进化 + DARTS 搜索空间 + 超网参数共享评估

1. 预热: 在 DARTS 超网上训练共享权重 w
2. 初始化: 生成均匀权重向量, 随机采样种群并评估
3. 进化: 对每个子问题, 从邻域选父代 → 交叉变异 → 评估 → Tchebycheff 聚合更新邻域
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
)
from nas.datasets import get_search_loaders

from .defaults import merge_moead_params, moead_param


def _generate_weight_vectors(n, num_obj=2):
    """生成 n 个均匀分布的权重向量(2目标)"""
    weights = []
    for i in range(n):
        w1 = i / max(n - 1, 1)
        weights.append(np.array([w1, 1.0 - w1]))
    return weights


def _tchebycheff(objective, weight, ref_point):
    """Tchebycheff 聚合函数(最小化)"""
    diff = np.array(objective) - np.array(ref_point)
    weighted = weight * diff
    weighted = np.where(weight < 1e-10, 0, weighted)
    return float(np.max(weighted))


def run_search(task, params, callbacks):
    """
    MOEA/D 搜索入口
    :return: dict(genotype, best_acc, best_epoch, params_m, flops_m, pareto_front, generation_history)
    """
    algorithm = getattr(task, "algorithm", None)
    params = merge_moead_params(params, algorithm)

    device = _resolve_device(params)
    if device.type == "cuda":
        cudnn.benchmark = True
        cudnn.enabled = True

    seed = int(moead_param(params, "seed", 2, algorithm))
    torch.manual_seed(seed)
    np.random.seed(seed)
    rng = np.random.default_rng(seed)

    warmup_epochs = int(moead_param(params, "warmup_epochs", 2, algorithm))
    population_size = int(moead_param(params, "population_size", 20, algorithm))
    num_generations = int(moead_param(params, "num_generations", 30, algorithm))
    neighborhood_size = min(int(moead_param(params, "neighborhood_size", 5, algorithm)), population_size - 1)
    crossover_prob = float(moead_param(params, "crossover_prob", 0.5, algorithm))
    mutation_prob = float(moead_param(params, "mutation_prob", 0.3, algorithm))
    init_channels = int(moead_param(params, "init_channels", 8, algorithm))
    layers = int(moead_param(params, "layers", 4, algorithm))
    learning_rate = float(moead_param(params, "learning_rate", 0.025, algorithm))
    momentum = float(moead_param(params, "momentum", 0.9, algorithm))
    weight_decay = float(moead_param(params, "weight_decay", 3e-4, algorithm))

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
            "MOEA/D | 设备:%s | 预热:%s | 种群:%s | 代数:%s | 邻域:%s | 目标:[精度↑, 参数量↓]",
            device, warmup_epochs, population_size, num_generations, neighborhood_size,
        )
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("正在构建 MOEA/D 超网...")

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

    # --- 初始化 ---
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("预热完成, 初始化 MOEA/D 种群与权重向量")

    weight_vectors = _generate_weight_vectors(population_size)
    distances = np.zeros((population_size, population_size))
    for i in range(population_size):
        for j in range(population_size):
            distances[i][j] = np.linalg.norm(weight_vectors[i] - weight_vectors[j])
    neighborhoods = [np.argsort(distances[i])[:neighborhood_size].tolist() for i in range(population_size)]

    population = []
    objectives_list = []
    ref_point = np.array([-1.0, 1e6])

    for init_idx in range(population_size):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")

        genotype = sample_random_genotype(steps=model._steps, multiplier=model._multiplier, rng=rng)
        start = time.time()
        val_acc, params_m = _evaluate_genotype(genotype)
        epoch_cursor += 1
        population.append(genotype)
        obj = (-val_acc, params_m)
        objectives_list.append(obj)
        ref_point[0] = min(ref_point[0], obj[0])
        ref_point[1] = min(ref_point[1], obj[1])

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

    # --- MOEA/D 进化 ---
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("种群就绪, 开始 MOEA/D 分解进化")

    best_acc = 0.0
    best_genotype = None
    best_epoch = 0
    step_in_gen = 0

    for gen_idx in range(1, num_generations + 1):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")

        perm = rng.permutation(population_size)

        for sub_idx in perm:
            if callbacks.is_cancelled():
                raise TaskCancelled("任务已被取消")

            neighbors = neighborhoods[sub_idx]
            parent_indices = rng.choice(neighbors, size=min(2, len(neighbors)), replace=False)
            parent_a = population[parent_indices[0]]
            parent_b = population[parent_indices[min(1, len(parent_indices) - 1)]]

            if rng.random() < crossover_prob:
                child = crossover_genotypes(parent_a, parent_b, rng)
            else:
                child = parent_a

            child = mutate_genotype_ga(
                child, rng, steps=model._steps, multiplier=model._multiplier,
                mutation_prob=mutation_prob,
            )

            start = time.time()
            val_acc, params_m = _evaluate_genotype(child)
            epoch_cursor += 1
            step_in_gen += 1
            child_obj = (-val_acc, params_m)

            ref_point[0] = min(ref_point[0], child_obj[0])
            ref_point[1] = min(ref_point[1], child_obj[1])

            for nb_idx in neighbors:
                w = weight_vectors[nb_idx]
                old_val = _tchebycheff(objectives_list[nb_idx], w, ref_point)
                new_val = _tchebycheff(child_obj, w, ref_point)
                if new_val <= old_val:
                    population[nb_idx] = child
                    objectives_list[nb_idx] = child_obj

            if val_acc > best_acc:
                best_acc = val_acc
                best_genotype = child
                best_epoch = epoch_cursor

            if step_in_gen % max(1, population_size // 3) == 0 or sub_idx == perm[-1]:
                callbacks.on_epoch(epoch_cursor, {
                    "train_loss": None,
                    "train_acc": None,
                    "val_loss": None,
                    "val_acc": round(val_acc, 2),
                    "extra": {
                        "phase": "evolve",
                        "generation": gen_idx,
                        "num_generations": num_generations,
                        "subproblem": int(sub_idx),
                        "epoch_time_s": round(time.time() - start, 1),
                        "genotype": genotype_to_dict(child),
                        "params_m": round(params_m, 4),
                        "objective": "accuracy↑, params↓",
                    },
                })

        pop_accs = [-o[0] for o in objectives_list]
        pop_params = [o[1] for o in objectives_list]
        non_dominated = []
        for i in range(population_size):
            dominated = False
            for j in range(population_size):
                if i == j:
                    continue
                if pop_accs[j] >= pop_accs[i] and pop_params[j] <= pop_params[i] and (pop_accs[j] > pop_accs[i] or pop_params[j] < pop_params[i]):
                    dominated = True
                    break
            if not dominated:
                non_dominated.append(i)

        generation_history.append({
            "generation": gen_idx,
            "step": epoch_cursor,
            "pareto_size": len(non_dominated),
            "best_acc": round(best_acc, 2),
            "pop_mean_acc": round(np.mean(pop_accs), 2),
            "pop_mean_params": round(np.mean(pop_params), 4),
        })

    if best_genotype is None and population:
        best_idx = max(range(len(objectives_list)), key=lambda i: -objectives_list[i][0])
        best_genotype = population[best_idx]
        best_acc = -objectives_list[best_idx][0]

    final_stats = {"params_m": None, "flops_m": None}
    if best_genotype:
        try:
            final_stats = measure_derived_network(
                best_genotype, init_channels=init_channels, layers=layers,
                num_classes=num_classes, in_channels=in_channels, in_size=in_size,
            )
        except Exception:
            pass

    final_pareto = []
    pop_accs = [-o[0] for o in objectives_list]
    pop_params = [o[1] for o in objectives_list]
    for i in range(population_size):
        dominated = False
        for j in range(population_size):
            if i == j:
                continue
            if pop_accs[j] >= pop_accs[i] and pop_params[j] <= pop_params[i] and (pop_accs[j] > pop_accs[i] or pop_params[j] < pop_params[i]):
                dominated = True
                break
        if not dominated:
            g = population[i]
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
                "val_acc": round(pop_accs[i], 2),
                "params_m": round(pop_params[i], 4),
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
