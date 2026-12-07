# -*- coding: utf-8 -*-
"""
超网构建与预热共享流程: 供 gp_bo / bananas / npenas 等代理类算法复用
与 RSPS/Random Search 相同的 DARTS 超网 + 共享权重预热范式
"""
import time

import numpy as np
import torch
import torch.backends.cudnn as cudnn
import torch.nn as nn

from nas.algorithms.protocol import TaskCancelled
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


def prepare_search(task, params, algorithm=None):
    """搜索阶段公共准备: 设备/种子/数据加载器/超网/优化器/batch 上限"""
    device = _resolve_device(params)
    if device.type == "cuda":
        cudnn.benchmark = True
        cudnn.enabled = True

    seed = int(params.get("seed", 2))
    torch.manual_seed(seed)
    np.random.seed(seed)
    rng = np.random.default_rng(seed)

    warmup_epochs = int(params.get("warmup_epochs", 2))
    train_queue, valid_queue, in_channels = get_search_loaders(task.dataset, params)
    num_classes = task.dataset.num_classes if task.dataset else 10

    criterion = nn.CrossEntropyLoss().to(device)
    model = Network(
        int(params.get("init_channels", 8)), num_classes, int(params.get("layers", 4)),
        criterion, in_channels=in_channels,
    ).to(device)
    optimizer = torch.optim.SGD(
        _weight_params(model),
        float(params.get("learning_rate", 0.025)),
        momentum=float(params.get("momentum", 0.9)),
        weight_decay=float(params.get("weight_decay", 3e-4)),
    )
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
        optimizer, float(max(warmup_epochs, 1)), eta_min=0.001,
    )

    max_batches = params.get("max_batches")
    if max_batches is not None and max_batches != "":
        max_batches = int(max_batches)
    else:
        max_batches = None
    valid_max_batches = _resolve_valid_batches(params, algorithm)

    return {
        "device": device,
        "rng": rng,
        "model": model,
        "criterion": criterion,
        "optimizer": optimizer,
        "scheduler": scheduler,
        "train_queue": train_queue,
        "valid_queue": valid_queue,
        "in_channels": in_channels,
        "num_classes": num_classes,
        "warmup_epochs": warmup_epochs,
        "max_batches": max_batches,
        "valid_max_batches": valid_max_batches,
    }


def run_warmup(ctx, callbacks, epoch_cursor=0):
    """预热超网共享权重; 每轮写一条 warmup 指标, 返回推进后的步数游标"""
    model = ctx["model"]
    rng = ctx["rng"]
    for epoch in range(ctx["warmup_epochs"]):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")
        if hasattr(callbacks, "on_epoch_start"):
            callbacks.on_epoch_start(epoch_cursor + 1)

        lr = ctx["scheduler"].get_last_lr()[0]
        start = time.time()
        train_loss, train_acc = _train_warmup_epoch(
            ctx["train_queue"], model, ctx["optimizer"], ctx["criterion"], ctx["device"], rng,
            callbacks=callbacks, max_batches=ctx["max_batches"],
        )
        probe = sample_random_genotype(steps=model._steps, multiplier=model._multiplier, rng=rng)
        valid_loss, valid_acc = _infer_genotype(
            ctx["valid_queue"], model, probe, ctx["criterion"], ctx["device"],
            max_batches=ctx["valid_max_batches"], callbacks=callbacks,
        )
        ctx["scheduler"].step()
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
    return epoch_cursor


def evaluate_genotype(ctx, genotype, callbacks):
    """用共享权重在验证集评估离散架构, 返回 (val_loss, val_acc)"""
    return _infer_genotype(
        ctx["valid_queue"], ctx["model"], genotype, ctx["criterion"], ctx["device"],
        max_batches=ctx["valid_max_batches"], callbacks=callbacks,
    )