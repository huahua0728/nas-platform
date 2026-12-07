# -*- coding: utf-8 -*-
"""
Random Search 搜索主流程 — DARTS 搜索空间 + 超网参数共享评估

1. 预热: 在 DARTS 超网上训练共享权重 w (与 RSPS 相同)
2. 采样: 随机生成 num_samples 个 Genotype, 用共享权重评估, 取最优
   与 RSPS 的区别: Random Search 是纯 baseline, 无进化/变异策略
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

from .defaults import merge_random_search_params, rs_param


def run_search(task, params, callbacks):
    """
    Random Search 搜索入口
    :return: dict(genotype, best_acc, best_epoch, params_m, flops_m, samples_evaluated, sample_history)
    """
    algorithm = getattr(task, "algorithm", None)
    params = merge_random_search_params(params, algorithm)

    device = _resolve_device(params)
    if device.type == "cuda":
        cudnn.benchmark = True
        cudnn.enabled = True

    seed = int(rs_param(params, "seed", 2, algorithm))
    torch.manual_seed(seed)
    np.random.seed(seed)
    rng = np.random.default_rng(seed)

    warmup_epochs = int(rs_param(params, "warmup_epochs", 2, algorithm))
    num_samples = int(rs_param(params, "num_samples", 20, algorithm))
    init_channels = int(rs_param(params, "init_channels", 8, algorithm))
    layers = int(rs_param(params, "layers", 4, algorithm))
    learning_rate = float(rs_param(params, "learning_rate", 0.025, algorithm))
    momentum = float(rs_param(params, "momentum", 0.9, algorithm))
    weight_decay = float(rs_param(params, "weight_decay", 3e-4, algorithm))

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
            "Random Search | 设备:%s | 预热:%s | 采样:%s个 | 通道:%s | 层数:%s",
            device, warmup_epochs, num_samples, init_channels, layers,
        )
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("正在构建 Random Search 超网...")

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
    sample_history = []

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
                "val_probe": True,
                "genotype": genotype_to_dict(probe),
            },
        })

        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")

    # --- 随机采样评估 ---
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("预热完成, 开始随机架构采样评估")

    for sample_idx in range(num_samples):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")

        genotype = sample_random_genotype(steps=model._steps, multiplier=model._multiplier, rng=rng)
        start = time.time()
        valid_loss, val_acc = _infer_genotype(
            valid_queue, model, genotype, criterion, device,
            max_batches=valid_max_batches, callbacks=callbacks,
        )
        epoch_cursor += 1
        is_best = val_acc > best_acc
        sample_history.append({
            "sample": sample_idx + 1,
            "step": epoch_cursor,
            "val_acc": round(val_acc, 2),
            "is_best": is_best,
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
                "phase": "sample",
                "sample_idx": sample_idx + 1,
                "num_samples": num_samples,
                "epoch_time_s": round(time.time() - start, 1),
                "genotype": genotype_to_dict(genotype),
                "is_best": is_best,
            },
        })

    if best_genotype is None:
        best_genotype = sample_random_genotype(steps=model._steps, multiplier=model._multiplier, rng=rng)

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
        "samples_evaluated": num_samples,
        "sample_history": sample_history,
    }
