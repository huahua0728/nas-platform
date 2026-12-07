# -*- coding: utf-8 -*-
"""
RSPS 搜索主流程 (Random Search with Parameter Sharing)
1. 预热: 在 DARTS 超网上用随机离散架构训练共享权重 w (不优化 alpha)
2. 采样: 随机生成 num_samples 个 Genotype, 用共享权重在验证集上评估, 取最优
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
from nas.algorithms.darts.utils import AvgrageMeter, accuracy
from nas.datasets import get_search_loaders

from .defaults import merge_rsps_params, rsps_param
from .genotype_utils import forward_with_genotype, sample_random_genotype


def _weight_params(model):
    """超网权重 w, 不含架构参数 alpha"""
    return [p for n, p in model.named_parameters() if "alphas" not in n]


def _train_warmup_epoch(train_queue, model, optimizer, criterion, device, rng, callbacks=None, max_batches=None):
    """预热一个 epoch: 每个 batch 随机采样架构, 仅更新共享权重"""
    objs = AvgrageMeter()
    top1 = AvgrageMeter()
    model.train()

    for step, (input_tensor, target) in enumerate(train_queue):
        if max_batches and step >= max_batches:
            break
        if callbacks:
            if step % 5 == 0 and callbacks.is_cancelled():
                raise TaskCancelled("任务已被取消")
            if hasattr(callbacks, "heartbeat"):
                callbacks.heartbeat()

        input_tensor = input_tensor.to(device)
        target = target.to(device)
        genotype = sample_random_genotype(steps=model._steps, multiplier=model._multiplier, rng=rng)

        optimizer.zero_grad()
        logits = forward_with_genotype(model, input_tensor, genotype)
        loss = criterion(logits, target)
        loss.backward()
        nn.utils.clip_grad_norm_(_weight_params(model), 5.0)
        optimizer.step()

        prec1 = accuracy(logits, target, topk=(1,))[0]
        n = input_tensor.size(0)
        objs.update(loss.item(), n)
        top1.update(prec1.item(), n)

    return objs.avg, top1.avg


def _infer_genotype(valid_queue, model, genotype, criterion, device, max_batches=None, callbacks=None):
    """用共享权重评估单个离散 Genotype 在验证集上的精度"""
    objs = AvgrageMeter()
    top1 = AvgrageMeter()
    model.eval()

    with torch.no_grad():
        for step, (input_tensor, target) in enumerate(valid_queue):
            if max_batches and step >= max_batches:
                break
            if callbacks is not None:
                if step % 5 == 0 and callbacks.is_cancelled():
                    raise TaskCancelled("任务已被取消")
                if hasattr(callbacks, "heartbeat"):
                    callbacks.heartbeat()
            input_tensor = input_tensor.to(device)
            target = target.to(device)
            logits = forward_with_genotype(model, input_tensor, genotype)
            loss = criterion(logits, target)
            prec1 = accuracy(logits, target, topk=(1,))[0]
            n = input_tensor.size(0)
            objs.update(loss.item(), n)
            top1.update(prec1.item(), n)

    return objs.avg, top1.avg


def _resolve_valid_batches(params, algorithm=None):
    """采样/预热验证 batch 上限: valid_max_batches 优先, 否则回退 max_batches"""
    merged = params or {}
    valid_limit = merged.get("valid_max_batches")
    if valid_limit is None or valid_limit == "":
        valid_limit = merged.get("max_batches")
    if valid_limit is None or valid_limit == "":
        return None
    return int(valid_limit)


def run_search(task, params, callbacks):
    """
    RSPS 搜索入口
    :return: dict(genotype, best_acc, best_epoch, params_m, flops_m, samples_evaluated)
    """
    algorithm = getattr(task, "algorithm", None)
    params = merge_rsps_params(params, algorithm)

    device = _resolve_device(params)
    if device.type == "cuda":
        cudnn.benchmark = True
        cudnn.enabled = True

    seed = int(rsps_param(params, "seed", 2, algorithm))
    torch.manual_seed(seed)
    np.random.seed(seed)
    rng = np.random.default_rng(seed)

    warmup_epochs = int(rsps_param(params, "warmup_epochs", 2, algorithm))
    num_samples = int(rsps_param(params, "num_samples", 8, algorithm))
    init_channels = int(rsps_param(params, "init_channels", 8, algorithm))
    layers = int(rsps_param(params, "layers", 4, algorithm))
    learning_rate = float(rsps_param(params, "learning_rate", 0.025, algorithm))
    momentum = float(rsps_param(params, "momentum", 0.9, algorithm))
    weight_decay = float(rsps_param(params, "weight_decay", 3e-4, algorithm))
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
            "RSPS | 设备:%s | 预热:%s轮 | 采样:%s个 | 通道:%s | 层数:%s | valid_max_batches:%s",
            device, warmup_epochs, num_samples, init_channels, layers, valid_max_batches,
        )
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("正在构建 RSPS 超网...")

    criterion = nn.CrossEntropyLoss().to(device)
    model = Network(init_channels, num_classes, layers, criterion, in_channels=in_channels)
    model = model.to(device)
    optimizer = torch.optim.SGD(
        _weight_params(model), learning_rate, momentum=momentum, weight_decay=weight_decay,
    )
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, float(max(warmup_epochs, 1)), eta_min=0.001)

    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("超网已就绪, 开始预热训练")

    epoch_cursor = 0
    warmup_val_acc = 0.0
    last_warmup_probe = None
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
        # 预热期用随机架构在验证集上估精度(仅作曲线参考)
        probe = sample_random_genotype(steps=model._steps, multiplier=model._multiplier, rng=rng)
        last_warmup_probe = probe
        valid_loss, valid_acc = _infer_genotype(
            valid_queue, model, probe, criterion, device, max_batches=valid_max_batches,
        )
        scheduler.step()
        warmup_val_acc = valid_acc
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
                "val_acc_note": "随机 probe 架构验证, 非固定架构, 仅供参考",
                "genotype": genotype_to_dict(probe),
            },
        })

        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")

    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("预热完成, 开始随机架构采样评估")

    best_genotype = None
    best_acc = warmup_val_acc
    best_epoch = epoch_cursor if warmup_epochs else 0
    sample_history = []

    for sample_idx in range(num_samples):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")

        genotype = sample_random_genotype(steps=model._steps, multiplier=model._multiplier, rng=rng)
        start = time.time()
        valid_loss, valid_acc = _infer_genotype(
            valid_queue, model, genotype, criterion, device, max_batches=valid_max_batches,
        )
        epoch_cursor += 1
        is_best = valid_acc > best_acc
        sample_history.append({
            "sample": sample_idx + 1,
            "step": epoch_cursor,
            "val_acc": round(valid_acc, 2),
            "is_best": is_best,
        })

        if is_best:
            best_acc = valid_acc
            best_genotype = genotype
            best_epoch = epoch_cursor

        callbacks.on_epoch(epoch_cursor, {
            "train_loss": None,
            "train_acc": None,
            "val_loss": round(valid_loss, 4),
            "val_acc": round(valid_acc, 2),
            "extra": {
                "phase": "sample",
                "sample_idx": sample_idx + 1,
                "num_samples": num_samples,
                "epoch_time_s": round(time.time() - start, 1),
                "genotype": genotype_to_dict(genotype),
                "is_best": valid_acc >= best_acc,
            },
        })

    if best_genotype is None:
        # 预热 probe 精度优于全部采样时, 沿用最后一轮 probe, 避免 genotype 与 best_acc 不对齐
        if last_warmup_probe is not None:
            best_genotype = last_warmup_probe
        else:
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
