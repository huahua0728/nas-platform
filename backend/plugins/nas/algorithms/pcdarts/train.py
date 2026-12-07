# -*- coding: utf-8 -*-
"""
PC-DARTS 搜索训练主循环(基于 DARTS train.py 扩展)
核心改进:
1. 部分连接: 每个中间节点只从 k 个前驱中采样, 减少内存开销
2. 边归一化: 对架构参数增加额外的边级 softmax 归一化

参考论文: PC-DARTS: Partial Channel Connections for Memory-Efficient Differentiable Architecture Search (ICLR 2020)
"""
import platform
import time

import numpy as np
import torch
import torch.backends.cudnn as cudnn
import torch.nn as nn
import torch.nn.functional as F

from nas.algorithms.protocol import TaskCancelled
from nas.datasets import get_search_loaders
from nas.algorithms.darts.genotypes import PRIMITIVES, alphas_to_genotype_dict
from nas.algorithms.darts.utils import AvgrageMeter, accuracy
from nas.algorithms.darts.eval_model import measure_derived_network
from nas.algorithms.darts.train import _resolve_device

from .architect import Architect
from .ops import Network


def _alpha_snapshot(model):
    """
    架构参数快照: 每条边对候选算子的softmax概率 + 边归一化权重
    结构: {ops: 算子名列表, normal: 14x8矩阵, reduce: 14x8矩阵, 
           beta_normal: 边权重, beta_reduce: 边权重, genotype: 离散架构}
    """
    with torch.no_grad():
        normal = F.softmax(model.alphas_normal, dim=-1).cpu().numpy()
        reduce_ = F.softmax(model.alphas_reduce, dim=-1).cpu().numpy()
        beta_normal = F.softmax(model.betas_normal, dim=0).cpu().numpy()
        beta_reduce = F.softmax(model.betas_reduce, dim=0).cpu().numpy()
    return {
        "ops": list(PRIMITIVES),
        "normal": np.round(normal, 4).tolist(),
        "reduce": np.round(reduce_, 4).tolist(),
        "beta_normal": np.round(beta_normal, 4).tolist(),
        "beta_reduce": np.round(beta_reduce, 4).tolist(),
        "genotype": alphas_to_genotype_dict(normal, reduce_),
    }


def _train_one_epoch(train_queue, valid_queue, model, architect, criterion, optimizer, device, lr,
                      callbacks=None, max_batches=None, unrolled=True):
    """一个epoch: 每个batch先用验证集更新alpha+beta, 再用训练集更新w"""
    objs = AvgrageMeter()
    top1 = AvgrageMeter()
    model.train()
    valid_iter = iter(valid_queue)

    for step, (input, target) in enumerate(train_queue):
        if max_batches and step >= max_batches:
            break
        if callbacks and step % 5 == 0 and callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")
        input = input.to(device)
        target = target.to(device)

        try:
            input_search, target_search = next(valid_iter)
        except StopIteration:
            valid_iter = iter(valid_queue)
            input_search, target_search = next(valid_iter)
        input_search = input_search.to(device)
        target_search = target_search.to(device)

        architect.step(input, target, input_search, target_search, lr, optimizer, unrolled=unrolled)

        optimizer.zero_grad()
        logits = model(input)
        loss = criterion(logits, target)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 5.0)
        optimizer.step()

        prec1 = accuracy(logits, target, topk=(1,))[0]
        n = input.size(0)
        objs.update(loss.item(), n)
        top1.update(prec1.item(), n)

    return objs.avg, top1.avg


def _infer(valid_queue, model, criterion, device, max_batches=None):
    """验证集评估"""
    objs = AvgrageMeter()
    top1 = AvgrageMeter()
    model.eval()

    with torch.no_grad():
        for step, (input, target) in enumerate(valid_queue):
            if max_batches and step >= max_batches:
                break
            input = input.to(device)
            target = target.to(device)

            logits = model(input)
            loss = criterion(logits, target)

            prec1 = accuracy(logits, target, topk=(1,))[0]
            n = input.size(0)
            objs.update(loss.item(), n)
            top1.update(prec1.item(), n)

    return objs.avg, top1.avg


def run_search(task, params, callbacks):
    """
    PC-DARTS搜索入口
    :param task: NasTask实例
    :param params: 合并后的任务参数字典
    :param callbacks: 需实现 on_epoch(epoch, metrics_dict) 与 is_cancelled()
    :return: dict(genotype, best_acc, best_epoch, params_m, flops_m)
    """
    device = _resolve_device(params)
    if device.type == "cuda":
        cudnn.benchmark = True
        cudnn.enabled = True
    torch.manual_seed(params.get("seed", 2))
    np.random.seed(params.get("seed", 2))

    epochs = int(params.get("epochs", 2))
    init_channels = int(params.get("init_channels", 16))
    layers = int(params.get("layers", 8))
    learning_rate = float(params.get("learning_rate", 0.025))
    momentum = float(params.get("momentum", 0.9))
    weight_decay = float(params.get("weight_decay", 3e-4))
    unrolled = not bool(params.get("first_order", False))
    k = int(params.get("k", 4))

    train_queue, valid_queue, in_channels = get_search_loaders(task.dataset, params)
    num_classes = task.dataset.num_classes if task.dataset else 10
    if hasattr(callbacks, "log"):
        callbacks.log(
            "计算设备: %s | 近似方式: %s | 部分连接k: %s | 输入通道: %s | 类别数: %s",
            device, "二阶" if unrolled else "一阶", k, in_channels, num_classes,
        )
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("正在构建 PC-DARTS 搜索网络...")

    criterion = nn.CrossEntropyLoss().to(device)
    model = Network(init_channels, num_classes, layers, criterion, in_channels=in_channels, k=k)
    model = model.to(device)
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("PC-DARTS 搜索网络已就绪, 开始训练")

    architect = Architect(model, params, device)
    optimizer = torch.optim.SGD(
        model.parameters(), learning_rate,
        momentum=momentum, weight_decay=weight_decay,
    )
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, float(epochs), eta_min=0.001)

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

        lr = scheduler.get_last_lr()[0]
        start = time.time()
        train_loss, train_acc = _train_one_epoch(
            train_queue, valid_queue, model, architect, criterion, optimizer, device, lr,
            callbacks=callbacks, max_batches=max_batches, unrolled=unrolled,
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
