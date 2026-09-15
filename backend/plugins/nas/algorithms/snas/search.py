# -*- coding: utf-8 -*-
"""
SNAS 搜索主循环
与 DARTS 区别: 单层优化, 训练集上联合更新权重 w 与架构参数 alpha;
前向使用 Gumbel-Softmax 采样离散架构 (Concrete 分布可微近似)。
"""
import time

import numpy as np
import torch
import torch.backends.cudnn as cudnn
import torch.nn as nn

from nas.algorithms.protocol import TaskCancelled
from nas.algorithms.darts.eval_model import measure_derived_network
from nas.algorithms.darts.train import _alpha_snapshot, _resolve_device
from nas.algorithms.darts.utils import AvgrageMeter, accuracy
from nas.datasets import get_search_loaders

from .network import SnasNetwork


def _weight_parameters(model):
    return [p for n, p in model.named_parameters() if "alphas" not in n]


def _temperature_for_epoch(epoch_index, total_epochs, tau_start, tau_min=0.1):
    """线性退火 Concrete 温度: epoch 从 1 开始"""
    if total_epochs <= 1:
        return tau_min
    progress = (epoch_index - 1) / float(total_epochs - 1)
    return tau_start + (tau_min - tau_start) * progress


def _train_one_epoch(train_queue, model, criterion, weight_optimizer, arch_optimizer, device,
                     temperature, callbacks=None, max_batches=None):
    objs = AvgrageMeter()
    top1 = AvgrageMeter()
    model.train()

    for step, (input_tensor, target) in enumerate(train_queue):
        if max_batches and step >= max_batches:
            break
        if callbacks and step % 5 == 0 and callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")

        input_tensor = input_tensor.to(device)
        target = target.to(device)

        weight_optimizer.zero_grad()
        arch_optimizer.zero_grad()
        logits = model(input_tensor, temperature=temperature)
        loss = criterion(logits, target)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 5.0)
        weight_optimizer.step()
        arch_optimizer.step()

        prec1 = accuracy(logits, target, topk=(1,))[0]
        n = input_tensor.size(0)
        objs.update(loss.item(), n)
        top1.update(prec1.item(), n)

    return objs.avg, top1.avg


def _infer(valid_queue, model, criterion, device, max_batches=None):
    objs = AvgrageMeter()
    top1 = AvgrageMeter()
    model.eval()

    with torch.no_grad():
        for step, (input_tensor, target) in enumerate(valid_queue):
            if max_batches and step >= max_batches:
                break
            input_tensor = input_tensor.to(device)
            target = target.to(device)

            logits = model(input_tensor)
            loss = criterion(logits, target)

            prec1 = accuracy(logits, target, topk=(1,))[0]
            n = input_tensor.size(0)
            objs.update(loss.item(), n)
            top1.update(prec1.item(), n)

    return objs.avg, top1.avg


def run_search(task, params, callbacks):
    """
    SNAS 搜索入口
    :return: dict(genotype, best_acc, best_epoch, params_m, flops_m)
    """
    device = _resolve_device(params)
    if device.type == "cuda":
        cudnn.benchmark = True
        cudnn.enabled = True
    seed = int(params.get("seed", 2))
    torch.manual_seed(seed)
    np.random.seed(seed)

    epochs = int(params.get("epochs", 2))
    init_channels = int(params.get("init_channels", 16))
    layers = int(params.get("layers", 8))
    learning_rate = float(params.get("learning_rate", 0.025))
    arch_learning_rate = float(params.get("arch_learning_rate", 3e-4))
    momentum = float(params.get("momentum", 0.9))
    weight_decay = float(params.get("weight_decay", 3e-4))
    arch_weight_decay = float(params.get("arch_weight_decay", 1e-3))
    tau_start = float(params.get("temperature", 1.0))
    tau_min = float(params.get("temperature_min", 0.1))

    train_queue, valid_queue, in_channels = get_search_loaders(task.dataset, params)
    num_classes = task.dataset.num_classes if task.dataset else 10
    if hasattr(callbacks, "log"):
        callbacks.log(
            "计算设备: %s | 优化: SNAS 单层+Gumbel-Softmax | 输入通道: %s | 类别数: %s",
            device, in_channels, num_classes,
        )
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("正在构建 SNAS 搜索网络...")

    criterion = nn.CrossEntropyLoss().to(device)
    model = SnasNetwork(init_channels, num_classes, layers, criterion, in_channels=in_channels)
    model = model.to(device)
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("搜索网络已就绪, 开始训练")

    weight_optimizer = torch.optim.SGD(
        _weight_parameters(model),
        learning_rate,
        momentum=momentum,
        weight_decay=weight_decay,
    )
    arch_optimizer = torch.optim.Adam(
        model.arch_parameters(),
        lr=arch_learning_rate,
        betas=(0.5, 0.999),
        weight_decay=arch_weight_decay,
    )
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(weight_optimizer, float(epochs), eta_min=0.001)

    max_batches = params.get("max_batches")
    if max_batches is not None and max_batches != "":
        max_batches = int(max_batches)
    else:
        max_batches = None

    best_acc, best_epoch = 0.0, 0
    for epoch in range(epochs):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")
        if hasattr(callbacks, "on_epoch_start"):
            callbacks.on_epoch_start(epoch + 1)

        temperature = _temperature_for_epoch(epoch + 1, epochs, tau_start, tau_min)
        lr = scheduler.get_last_lr()[0]
        start = time.time()
        train_loss, train_acc = _train_one_epoch(
            train_queue, model, criterion, weight_optimizer, arch_optimizer, device,
            temperature, callbacks=callbacks, max_batches=max_batches,
        )
        valid_loss, valid_acc = _infer(valid_queue, model, criterion, device, max_batches=max_batches)
        scheduler.step()

        if valid_acc > best_acc:
            best_acc = valid_acc
            best_epoch = epoch + 1

        callbacks.on_epoch(epoch + 1, {
            "train_loss": round(train_loss, 4),
            "train_acc": round(train_acc, 2),
            "val_loss": round(valid_loss, 4),
            "val_acc": round(valid_acc, 2),
            "extra": {
                "lr": lr,
                "arch_lr": arch_learning_rate,
                "temperature": round(temperature, 4),
                "epoch_time_s": round(time.time() - start, 1),
                "alphas": _alpha_snapshot(model),
            },
        })

        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")

    genotype = model.genotype()
    in_size = task.dataset.image_size if task.dataset else 32
    try:
        stats = measure_derived_network(
            genotype,
            init_channels=init_channels,
            layers=layers,
            num_classes=num_classes,
            in_channels=in_channels,
            in_size=in_size,
        )
    except Exception as exc:
        stats = {"params_m": None, "flops_m": None}
        if hasattr(callbacks, "log"):
            callbacks.log("派生网络参数量/FLOPs统计失败, 已跳过: %s", exc)

    return {
        "genotype": genotype,
        "best_acc": round(best_acc, 2),
        "best_epoch": best_epoch,
        "params_m": stats["params_m"],
        "flops_m": stats["flops_m"],
    }
