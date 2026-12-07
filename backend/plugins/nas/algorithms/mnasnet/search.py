# -*- coding: utf-8 -*-
"""
MnasNet (Google CVPR 2019) — 多目标 RL 架构搜索

在 DARTS 搜索空间超网上:
1. 预热: 随机架构训练共享权重 w
2. RL 控制器采样子架构 -> 更新 w -> 验证精度 + 参数量/FLOPs 复合 reward -> REINFORCE 更新控制器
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
from nas.algorithms.rl_nas.controller import MicroController
from nas.algorithms.rl_nas.multi_objective import compute_mnas_reward, compute_mnas_score
from nas.algorithms.rl_nas.search_utils import (
    _infer_genotype,
    _resolve_valid_batches,
    _train_warmup_epoch,
    _weight_params,
    train_genotype_batches,
)
from nas.datasets import get_search_loaders


def _measure_genotype_stats(genotype, *, init_channels, layers, num_classes, in_channels, in_size):
    try:
        return measure_derived_network(
            genotype,
            init_channels=init_channels,
            layers=layers,
            num_classes=num_classes,
            in_channels=in_channels,
            in_size=in_size,
        )
    except Exception:
        return {"params_m": 0.0, "flops_m": 0.0}


def run_search(task, params, callbacks):
    """
    MnasNet 搜索入口
    :return: dict(genotype, best_acc, best_epoch, params_m, flops_m, controller_history, ...)
    """
    device = _resolve_device(params)
    if device.type == "cuda":
        cudnn.benchmark = True
        cudnn.enabled = True

    seed = int(params.get("seed", 2))
    torch.manual_seed(seed)
    np.random.seed(seed)
    rng = np.random.default_rng(seed)

    warmup_epochs = int(params.get("warmup_epochs", 2))
    controller_steps = int(params.get("controller_steps", 20))
    init_channels = int(params.get("init_channels", 8))
    layers = int(params.get("layers", 4))
    learning_rate = float(params.get("learning_rate", 0.025))
    controller_lr = float(params.get("controller_lr", 0.00035))
    momentum = float(params.get("momentum", 0.9))
    weight_decay = float(params.get("weight_decay", 3e-4))
    train_batches_per_step = int(params.get("train_batches_per_step", 4))
    baseline_decay = float(params.get("baseline_decay", 0.95))
    params_penalty = float(params.get("params_penalty", 0.5))
    flops_penalty = float(params.get("flops_penalty", 0.5))
    target_params_m = float(params.get("target_params_m", 1.0))
    target_flops_m = float(params.get("target_flops_m", 50.0))

    max_batches = params.get("max_batches")
    if max_batches is not None and max_batches != "":
        max_batches = int(max_batches)
    else:
        max_batches = None
    valid_max_batches = _resolve_valid_batches(params)

    train_queue, valid_queue, in_channels = get_search_loaders(task.dataset, params)
    num_classes = task.dataset.num_classes if task.dataset else 10
    in_size = task.dataset.image_size if task.dataset else 32

    reward_kwargs = {
        "params_penalty": params_penalty,
        "flops_penalty": flops_penalty,
        "target_params_m": target_params_m,
        "target_flops_m": target_flops_m,
    }

    if hasattr(callbacks, "log"):
        callbacks.log(
            "MnasNet | 设备:%s | 预热:%s | 控制器步:%s | 参量惩罚:%s | FLOPs惩罚:%s | 通道:%s | 层数:%s",
            device, warmup_epochs, controller_steps, params_penalty, flops_penalty, init_channels, layers,
        )
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("正在构建 MnasNet 超网与多目标 RL 控制器...")

    criterion = nn.CrossEntropyLoss().to(device)
    model = Network(init_channels, num_classes, layers, criterion, in_channels=in_channels)
    model = model.to(device)
    controller = MicroController(steps=model._steps, multiplier=model._multiplier).to(device)

    weight_optimizer = torch.optim.SGD(
        _weight_params(model), learning_rate, momentum=momentum, weight_decay=weight_decay,
    )
    controller_optimizer = torch.optim.Adam(controller.parameters(), lr=controller_lr)
    warmup_scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
        weight_optimizer, float(max(warmup_epochs, 1)), eta_min=0.001,
    )

    epoch_cursor = 0
    best_genotype = None
    best_acc = 0.0
    best_score = float("-inf")
    best_epoch = 0
    controller_history = []
    reward_baseline = 0.0

    # --- 预热 ---
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("超网已就绪, 开始 MnasNet 预热训练")

    for epoch in range(warmup_epochs):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")
        if hasattr(callbacks, "on_epoch_start"):
            callbacks.on_epoch_start(epoch + 1)

        lr = warmup_scheduler.get_last_lr()[0]
        start = time.time()
        train_loss, train_acc = _train_warmup_epoch(
            train_queue, model, weight_optimizer, criterion, device, rng,
            callbacks=callbacks, max_batches=max_batches,
        )
        probe_genotype, _ = controller.sample(device)
        valid_loss, valid_acc = _infer_genotype(
            valid_queue, model, probe_genotype, criterion, device,
            max_batches=valid_max_batches, callbacks=callbacks,
        )
        warmup_scheduler.step()
        epoch_cursor += 1

        callbacks.on_epoch(epoch_cursor, {
            "train_loss": round(train_loss, 4),
            "train_acc": round(train_acc, 2),
            "val_loss": round(valid_loss, 4),
            "val_acc": round(valid_acc, 2),
            "extra": {
                "lr": lr,
                "phase": "warmup",
                "epoch_time_s": round(time.time() - start, 1),
            },
        })

    # --- 多目标 RL 控制器搜索 ---
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("预热完成, 开始 MnasNet 多目标 RL 搜索")

    for step in range(controller_steps):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")
        if hasattr(callbacks, "on_epoch_start"):
            callbacks.on_epoch_start(epoch_cursor + 1)

        start = time.time()
        genotype, log_prob = controller.sample(device)

        train_loss, train_acc = train_genotype_batches(
            train_queue, model, weight_optimizer, criterion, device, genotype,
            num_batches=train_batches_per_step,
            callbacks=callbacks,
            max_batches=max_batches,
        )
        valid_loss, valid_acc = _infer_genotype(
            valid_queue, model, genotype, criterion, device,
            max_batches=valid_max_batches, callbacks=callbacks,
        )
        if hasattr(callbacks, "heartbeat"):
            callbacks.heartbeat("正在统计子架构参数量/FLOPs...")
        stats = _measure_genotype_stats(
            genotype,
            init_channels=init_channels,
            layers=layers,
            num_classes=num_classes,
            in_channels=in_channels,
            in_size=in_size,
        )
        params_m = stats.get("params_m") or 0.0
        flops_m = stats.get("flops_m") or 0.0
        reward = compute_mnas_reward(
            valid_acc, params_m, flops_m, **reward_kwargs,
        )
        score = compute_mnas_score(
            valid_acc, params_m, flops_m, **reward_kwargs,
        )
        reward_baseline = baseline_decay * reward_baseline + (1 - baseline_decay) * reward

        controller_optimizer.zero_grad()
        loss = controller.policy_loss(log_prob, reward, reward_baseline)
        loss.backward()
        nn.utils.clip_grad_norm_(controller.parameters(), 5.0)
        controller_optimizer.step()

        epoch_cursor += 1
        if score > best_score:
            best_score = score
            best_acc = valid_acc
            best_epoch = epoch_cursor
            best_genotype = genotype

        step_record = {
            "step": step + 1,
            "val_acc": round(valid_acc, 2),
            "reward": round(reward, 2),
            "score": round(score, 2),
            "baseline": round(reward_baseline, 2),
            "params_m": params_m,
            "flops_m": flops_m,
            "genotype": genotype_to_dict(genotype),
        }
        controller_history.append(step_record)

        callbacks.on_epoch(epoch_cursor, {
            "train_loss": round(train_loss, 4),
            "train_acc": round(train_acc, 2),
            "val_loss": round(valid_loss, 4),
            "val_acc": round(valid_acc, 2),
            "extra": {
                "phase": "controller",
                "controller_step": step + 1,
                "reward": round(reward, 2),
                "score": round(score, 2),
                "baseline": round(reward_baseline, 2),
                "params_m": params_m,
                "flops_m": flops_m,
                "epoch_time_s": round(time.time() - start, 1),
            },
        })

    if best_genotype is None:
        best_genotype, _ = controller.sample(device)

    try:
        final_stats = measure_derived_network(
            best_genotype,
            init_channels=init_channels,
            layers=layers,
            num_classes=num_classes,
            in_channels=in_channels,
            in_size=in_size,
        )
    except Exception as exc:
        final_stats = {"params_m": None, "flops_m": None}
        if hasattr(callbacks, "log"):
            callbacks.log("派生网络参数量/FLOPs统计失败, 已跳过: %s", exc)

    return {
        "genotype": best_genotype,
        "best_acc": round(best_acc, 2),
        "best_score": round(best_score, 2) if best_score > float("-inf") else None,
        "best_epoch": best_epoch,
        "params_m": final_stats["params_m"],
        "flops_m": final_stats["flops_m"],
        "controller_history": controller_history,
        "warmup_epochs": warmup_epochs,
        "controller_steps": controller_steps,
        "params_penalty": params_penalty,
        "flops_penalty": flops_penalty,
        "target_params_m": target_params_m,
        "target_flops_m": target_flops_m,
    }
