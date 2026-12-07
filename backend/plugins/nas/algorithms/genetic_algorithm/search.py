# -*- coding: utf-8 -*-
"""
Genetic Algorithm 搜索主流程 — DARTS 搜索空间 + 超网参数共享评估

1. 预热: 在 DARTS 超网上训练共享权重 w
2. 初始化种群: 随机采样 population_size 个 Genotype 并评估
3. 进化: 每代锦标赛选择两个父代 → 交叉 → 变异 → 评估 → 替换最差个体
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
from nas.datasets import get_search_loaders

from .defaults import merge_ga_params, ga_param
from .genotype_utils import crossover_genotypes, mutate_genotype_ga, tournament_select


def run_search(task, params, callbacks):
    """
    GA 搜索入口
    :return: dict(genotype, best_acc, best_epoch, params_m, flops_m, generation_history)
    """
    algorithm = getattr(task, "algorithm", None)
    params = merge_ga_params(params, algorithm)

    device = _resolve_device(params)
    if device.type == "cuda":
        cudnn.benchmark = True
        cudnn.enabled = True

    seed = int(ga_param(params, "seed", 2, algorithm))
    torch.manual_seed(seed)
    np.random.seed(seed)
    rng = np.random.default_rng(seed)

    warmup_epochs = int(ga_param(params, "warmup_epochs", 2, algorithm))
    population_size = int(ga_param(params, "population_size", 10, algorithm))
    num_generations = int(ga_param(params, "num_generations", 20, algorithm))
    tournament_size = int(ga_param(params, "tournament_size", 3, algorithm))
    crossover_prob = float(ga_param(params, "crossover_prob", 0.5, algorithm))
    mutation_prob = float(ga_param(params, "mutation_prob", 0.3, algorithm))
    init_channels = int(ga_param(params, "init_channels", 8, algorithm))
    layers = int(ga_param(params, "layers", 4, algorithm))
    learning_rate = float(ga_param(params, "learning_rate", 0.025, algorithm))
    momentum = float(ga_param(params, "momentum", 0.9, algorithm))
    weight_decay = float(ga_param(params, "weight_decay", 3e-4, algorithm))

    max_batches = params.get("max_batches")
    if max_batches is not None and max_batches != "":
        max_batches = int(max_batches)
    else:
        max_batches = None
    valid_max_batches = _resolve_valid_batches(params, algorithm)

    train_queue, valid_queue, in_channels = get_search_loaders(task.dataset, params)
    num_classes = task.dataset.num_classes if task.dataset else 10

    if hasattr(callbacks, "log"):
        callbacks.log(
            "GA | 设备:%s | 预热:%s | 种群:%s | 代数:%s | 锦标赛:%s | 交叉率:%s | 变异率:%s",
            device, warmup_epochs, population_size, num_generations,
            tournament_size, crossover_prob, mutation_prob,
        )
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("正在构建 GA 超网...")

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
    best_genotype = None
    best_acc = 0.0
    best_epoch = 0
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
                "warmup_epoch": epoch + 1,
                "genotype": genotype_to_dict(probe),
            },
        })

        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")

    # --- 初始化种群 ---
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("预热完成, 初始化 GA 种群")

    population = []

    for init_idx in range(population_size):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")

        genotype = sample_random_genotype(steps=model._steps, multiplier=model._multiplier, rng=rng)
        start = time.time()
        valid_loss, val_acc = _infer_genotype(
            valid_queue, model, genotype, criterion, device,
            max_batches=valid_max_batches, callbacks=callbacks,
        )
        epoch_cursor += 1
        population.append({"genotype": genotype, "val_acc": val_acc})

        is_best = val_acc > best_acc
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
                "phase": "init",
                "init_idx": init_idx + 1,
                "population_size": population_size,
                "epoch_time_s": round(time.time() - start, 1),
                "genotype": genotype_to_dict(genotype),
                "is_best": is_best,
            },
        })

    # --- 遗传进化 ---
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("种群就绪, 开始遗传进化")

    for gen_idx in range(1, num_generations + 1):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")

        parent_a = tournament_select(population, tournament_size, rng)
        parent_b = tournament_select(population, tournament_size, rng)

        if rng.random() < crossover_prob:
            child_genotype = crossover_genotypes(parent_a["genotype"], parent_b["genotype"], rng)
        else:
            child_genotype = parent_a["genotype"]

        child_genotype = mutate_genotype_ga(
            child_genotype, rng, steps=model._steps, multiplier=model._multiplier,
            mutation_prob=mutation_prob,
        )

        start = time.time()
        valid_loss, child_acc = _infer_genotype(
            valid_queue, model, child_genotype, criterion, device,
            max_batches=valid_max_batches, callbacks=callbacks,
        )
        epoch_cursor += 1

        worst_idx = min(range(len(population)), key=lambda i: population[i]["val_acc"])
        replaced = child_acc > population[worst_idx]["val_acc"]
        if replaced:
            population[worst_idx] = {"genotype": child_genotype, "val_acc": child_acc}

        gen_best = max(population, key=lambda x: x["val_acc"])
        is_best = gen_best["val_acc"] > best_acc
        if is_best:
            best_acc = gen_best["val_acc"]
            best_genotype = gen_best["genotype"]
            best_epoch = epoch_cursor

        pop_accs = [round(p["val_acc"], 2) for p in population]
        generation_history.append({
            "generation": gen_idx,
            "step": epoch_cursor,
            "child_acc": round(child_acc, 2),
            "best_acc": round(best_acc, 2),
            "pop_mean_acc": round(np.mean(pop_accs), 2),
            "pop_max_acc": round(max(pop_accs), 2),
            "replaced": replaced,
            "is_best": is_best,
        })

        callbacks.on_epoch(epoch_cursor, {
            "train_loss": None,
            "train_acc": None,
            "val_loss": round(valid_loss, 4),
            "val_acc": round(child_acc, 2),
            "extra": {
                "phase": "evolve",
                "generation": gen_idx,
                "num_generations": num_generations,
                "epoch_time_s": round(time.time() - start, 1),
                "genotype": genotype_to_dict(child_genotype),
                "parent_a_genotype": genotype_to_dict(parent_a["genotype"]),
                "parent_b_genotype": genotype_to_dict(parent_b["genotype"]),
                "replaced": replaced,
                "is_best": is_best,
                "pop_mean_acc": round(np.mean(pop_accs), 2),
                "pop_max_acc": round(max(pop_accs), 2),
            },
        })

    if best_genotype is None and population:
        best_genotype = max(population, key=lambda x: x["val_acc"])["genotype"]

    in_size = task.dataset.image_size if task.dataset else 32
    try:
        stats = measure_derived_network(
            best_genotype,
            init_channels=init_channels,
            layers=layers,
            num_classes=num_classes,
            in_channels=in_channels,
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
        "population_size": population_size,
        "num_generations": num_generations,
        "generation_history": generation_history,
    }
