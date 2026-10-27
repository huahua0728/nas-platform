# -*- coding: utf-8 -*-
"""
AmoebaNet (Google CVPR 2019) — Regularized Evolution + 锦标赛父代选择

与 RE 共用 DARTS 搜索空间与超网权重共享评估; 进化阶段通过锦标赛从种群中选取父代再变异,
而非 RE 的 FIFO 取最老个体。
"""
import time
from collections import deque

import numpy as np
import torch
import torch.backends.cudnn as cudnn
import torch.nn as nn

from nas.algorithms.protocol import TaskCancelled
from nas.algorithms.darts.eval_model import measure_derived_network
from nas.algorithms.darts.genotypes import genotype_to_dict
from nas.algorithms.darts.ops import Network
from nas.algorithms.darts.train import _resolve_device
from nas.algorithms.re.genotype_utils import mutate_genotype
from nas.algorithms.rsps.genotype_utils import sample_random_genotype
from nas.algorithms.rsps.search import (
    _infer_genotype,
    _resolve_valid_batches,
    _train_warmup_epoch,
    _weight_params,
)
from nas.datasets import get_search_loaders

from .defaults import amoebanet_param, merge_amoebanet_params


def _tournament_parent(population, tournament_size, rng):
    """从种群中随机抽取 tournament_size 个个体, 返回验证精度最高者的 genotype"""
    size = min(int(tournament_size), len(population))
    indices = rng.choice(len(population), size=size, replace=False)
    best_idx = max(indices, key=lambda i: population[i]["val_acc"])
    return population[best_idx]["genotype"]


def run_search(task, params, callbacks):
    """
    AmoebaNet 搜索入口
    :return: dict(genotype, best_acc, best_epoch, params_m, flops_m, cycle_history, ...)
    """
    algorithm = getattr(task, "algorithm", None)
    params = merge_amoebanet_params(params, algorithm)

    device = _resolve_device(params)
    if device.type == "cuda":
        cudnn.benchmark = True
        cudnn.enabled = True

    seed = int(amoebanet_param(params, "seed", 2, algorithm))
    torch.manual_seed(seed)
    np.random.seed(seed)
    rng = np.random.default_rng(seed)

    warmup_epochs = int(amoebanet_param(params, "warmup_epochs", 2, algorithm))
    population_size = int(amoebanet_param(params, "population_size", 8, algorithm))
    num_cycles = int(amoebanet_param(params, "num_cycles", 20, algorithm))
    tournament_size = int(amoebanet_param(params, "tournament_size", 3, algorithm))
    init_channels = int(amoebanet_param(params, "init_channels", 8, algorithm))
    layers = int(amoebanet_param(params, "layers", 4, algorithm))
    learning_rate = float(amoebanet_param(params, "learning_rate", 0.025, algorithm))
    momentum = float(amoebanet_param(params, "momentum", 0.9, algorithm))
    weight_decay = float(amoebanet_param(params, "weight_decay", 3e-4, algorithm))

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
            "AmoebaNet | 设备:%s | 预热:%s | 种群:%s | 进化:%s轮 | 锦标赛:%s | 通道:%s | 层数:%s",
            device, warmup_epochs, population_size, num_cycles, tournament_size, init_channels, layers,
        )
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("正在构建 AmoebaNet 超网...")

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
    cycle_history = []

    # --- 预热 ---
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("超网已就绪, 开始 AmoebaNet 预热训练")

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
            valid_queue, model, probe, criterion, device, max_batches=valid_max_batches,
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
                "val_probe": True,
                "val_acc_note": "随机 probe 架构验证, 仅供参考",
                "genotype": genotype_to_dict(probe),
            },
        })

        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")

    # --- 初始化种群 ---
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("预热完成, 初始化 AmoebaNet 进化种群")

    population = deque(maxlen=population_size)

    for init_idx in range(population_size):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")

        genotype = sample_random_genotype(steps=model._steps, multiplier=model._multiplier, rng=rng)
        start = time.time()
        valid_loss, val_acc = _infer_genotype(
            valid_queue, model, genotype, criterion, device, max_batches=valid_max_batches,
        )
        epoch_cursor += 1
        population.append({"genotype": genotype, "val_acc": val_acc})

        is_best = val_acc > best_acc
        if is_best:
            best_acc = val_acc
            best_genotype = genotype
            best_epoch = epoch_cursor

        cycle_history.append({
            "cycle": init_idx + 1,
            "step": epoch_cursor,
            "phase": "init",
            "val_acc": round(val_acc, 2),
            "is_best": is_best,
        })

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

    # --- 进化轮次 (锦标赛选择 + FIFO 正则化) ---
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("种群就绪, 开始 AmoebaNet Regularized Evolution")

    for cycle_idx in range(1, num_cycles + 1):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")

        parent = _tournament_parent(population, tournament_size, rng)
        child = mutate_genotype(parent, rng, steps=model._steps, multiplier=model._multiplier)
        start = time.time()
        valid_loss, val_acc = _infer_genotype(
            valid_queue, model, child, criterion, device, max_batches=valid_max_batches,
        )
        population.append({"genotype": child, "val_acc": val_acc})
        epoch_cursor += 1

        is_best = val_acc > best_acc
        if is_best:
            best_acc = val_acc
            best_genotype = child
            best_epoch = epoch_cursor

        cycle_history.append({
            "cycle": cycle_idx,
            "step": epoch_cursor,
            "phase": "cycle",
            "val_acc": round(val_acc, 2),
            "is_best": is_best,
        })

        callbacks.on_epoch(epoch_cursor, {
            "train_loss": None,
            "train_acc": None,
            "val_loss": round(valid_loss, 4),
            "val_acc": round(val_acc, 2),
            "extra": {
                "phase": "cycle",
                "cycle_idx": cycle_idx,
                "num_cycles": num_cycles,
                "tournament_size": tournament_size,
                "epoch_time_s": round(time.time() - start, 1),
                "genotype": genotype_to_dict(child),
                "parent_genotype": genotype_to_dict(parent),
                "is_best": is_best,
            },
        })

    if best_genotype is None and population:
        best_genotype = population[-1]["genotype"]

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
        "num_cycles": num_cycles,
        "tournament_size": tournament_size,
        "cycle_history": cycle_history,
    }
