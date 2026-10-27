# -*- coding: utf-8 -*-
"""RL-NAS 搜索公共训练/评估工具"""
import torch
import torch.nn as nn

from nas.algorithms.darts.utils import AvgrageMeter, accuracy
from nas.algorithms.protocol import TaskCancelled
from nas.algorithms.rsps.genotype_utils import forward_with_genotype, sample_random_genotype
from nas.algorithms.rsps.search import _infer_genotype, _resolve_valid_batches, _train_warmup_epoch, _weight_params


def train_genotype_batches(
    train_queue,
    model,
    optimizer,
    criterion,
    device,
    genotype,
    num_batches,
    callbacks=None,
    max_batches=None,
):
    """用固定 Genotype 在超网上训练若干 batch (ENAS 子模型权重共享训练)"""
    if num_batches <= 0:
        return 0.0, 0.0

    objs = AvgrageMeter()
    top1 = AvgrageMeter()
    model.train()
    trained = 0

    for step, (input_tensor, target) in enumerate(train_queue):
        if trained >= num_batches:
            break
        if max_batches and step >= max_batches:
            break
        if callbacks and step % 5 == 0:
            if callbacks.is_cancelled():
                raise TaskCancelled("任务已被取消")
            if hasattr(callbacks, "heartbeat"):
                callbacks.heartbeat()

        input_tensor = input_tensor.to(device)
        target = target.to(device)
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
        trained += 1

    if trained == 0:
        return 0.0, 0.0
    return objs.avg, top1.avg


def train_genotype_epochs(
    train_queue,
    model,
    optimizer,
    criterion,
    device,
    genotype,
    num_epochs,
    callbacks=None,
    max_batches=None,
    scheduler=None,
):
    """用固定 Genotype 训练若干 epoch (NASNet 每 episode 独立训练子网络)"""
    train_loss_sum = 0.0
    train_acc_sum = 0.0
    for _ in range(max(int(num_epochs), 0)):
        loss, acc = train_genotype_batches(
            train_queue, model, optimizer, criterion, device, genotype,
            num_batches=10**9,
            callbacks=callbacks,
            max_batches=max_batches,
        )
        train_loss_sum += loss
        train_acc_sum += acc
        if scheduler is not None:
            scheduler.step()
    epochs = max(int(num_epochs), 0)
    if epochs == 0:
        return 0.0, 0.0
    return train_loss_sum / epochs, train_acc_sum / epochs


__all__ = [
    "_infer_genotype",
    "_resolve_valid_batches",
    "_train_warmup_epoch",
    "_weight_params",
    "forward_with_genotype",
    "sample_random_genotype",
    "train_genotype_batches",
    "train_genotype_epochs",
]
