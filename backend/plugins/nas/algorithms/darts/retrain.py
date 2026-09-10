# -*- coding: utf-8 -*-
"""
DARTS 重训评估阶段(适配自 quark0/darts cnn/train.py)
搜索产出genotype后, 按派生网络从头训练, 以测试集精度评估架构真实质量
- 训练集: 全量训练集(搜索期只用了其中一半), 带Cutout增强
- 验证集: 数据集测试集(搜索期未参与, 评估无偏)
- 损失: 主损失 + 0.4*辅助损失; 优化: SGD + 余弦退火; 正则: DropPath随深度线性增长
"""
import os
import time

import torch
import torch.backends.cudnn as cudnn
import torch.nn as nn
import torch.utils
import torchvision.datasets as dset
import torchvision.transforms as transforms
from django.conf import settings

from application import settings as app_settings

from .eval_model import NetworkCNN
from .genotypes import dict_to_genotype
from .train import CIFAR_MEAN, CIFAR_STD, MNIST_MEAN, MNIST_STD, TaskCancelled, _resolve_device
from .utils import AvgrageMeter, Cutout, accuracy, count_flops_m, count_parameters_m

# 辅助损失权重, DARTS论文标准值
AUXILIARY_WEIGHT = 0.4


def _build_cifar10_eval(root, params):
    train_transform = transforms.Compose([
        transforms.RandomCrop(32, padding=4),
        transforms.RandomHorizontalFlip(),
        transforms.ToTensor(),
        transforms.Normalize(CIFAR_MEAN, CIFAR_STD),
    ])
    if params.get("cutout", True):
        train_transform.transforms.append(Cutout(16))
    valid_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(CIFAR_MEAN, CIFAR_STD),
    ])
    train_data = dset.CIFAR10(root=root, train=True, download=True, transform=train_transform)
    valid_data = dset.CIFAR10(root=root, train=False, download=True, transform=valid_transform)
    return train_data, valid_data, 3


def _build_mnist_eval(root, params):
    base_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(MNIST_MEAN, MNIST_STD),
    ])
    train_data = dset.MNIST(root=root, train=True, download=True, transform=base_transform)
    valid_data = dset.MNIST(root=root, train=False, download=True, transform=base_transform)
    return train_data, valid_data, 1


EVAL_DATASET_BUILDERS = {
    "cifar10": _build_cifar10_eval,
    "mnist": _build_mnist_eval,
}


def _get_eval_loaders(dataset, params):
    """全量训练集 + 测试集验证(区别于搜索期的半量切分)"""
    code = dataset.code if dataset else "cifar10"
    builder = EVAL_DATASET_BUILDERS.get(code)
    if not builder:
        raise ValueError(f"数据集 [{code}] 暂不支持, 可选: {list(EVAL_DATASET_BUILDERS.keys())}")

    root = dataset.path if dataset and dataset.path else os.path.join(app_settings.BASE_DIR, "data", code)
    os.makedirs(root, exist_ok=True)
    train_data, valid_data, in_channels = builder(root, params)

    batch_size = params.get("batch_size", 96)
    train_queue = torch.utils.data.DataLoader(
        train_data, batch_size=batch_size, shuffle=True, pin_memory=False, num_workers=0,
    )
    valid_queue = torch.utils.data.DataLoader(
        valid_data, batch_size=batch_size, shuffle=False, pin_memory=False, num_workers=0,
    )
    return train_queue, valid_queue, in_channels


def _train_one_epoch(train_queue, model, criterion, optimizer, device, aux_weight,
                     callbacks=None, max_batches=None):
    objs = AvgrageMeter()
    top1 = AvgrageMeter()
    model.train()

    for step, (input, target) in enumerate(train_queue):
        if max_batches and step >= max_batches:
            break
        if callbacks and step % 5 == 0 and callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")
        input = input.to(device)
        target = target.to(device)

        optimizer.zero_grad()
        logits, logits_aux = model(input)
        loss = criterion(logits, target)
        if logits_aux is not None:
            loss = loss + aux_weight * criterion(logits_aux, target)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 5.0)
        optimizer.step()

        prec1 = accuracy(logits, target, topk=(1,))[0]
        n = input.size(0)
        objs.update(loss.item(), n)
        top1.update(prec1.item(), n)

    return objs.avg, top1.avg


def _infer(valid_queue, model, criterion, device, max_batches=None):
    objs = AvgrageMeter()
    top1 = AvgrageMeter()
    model.eval()

    with torch.no_grad():
        for step, (input, target) in enumerate(valid_queue):
            if max_batches and step >= max_batches:
                break
            input = input.to(device)
            target = target.to(device)
            logits, _ = model(input)
            loss = criterion(logits, target)
            prec1 = accuracy(logits, target, topk=(1,))[0]
            n = input.size(0)
            objs.update(loss.item(), n)
            top1.update(prec1.item(), n)

    return objs.avg, top1.avg


def run_retrain(task, params, callbacks, genotype_dict):
    """
    重训评估入口
    :param task: NasTask实例
    :param params: 重训参数字典
    :param callbacks: 需实现 on_epoch / is_cancelled / log
    :param genotype_dict: NasResult.genotype(搜索产出的架构)
    :return: dict(best_acc, best_epoch, params_m, flops_m, model_rel_path)
    """
    device = _resolve_device(params)
    if device.type == "cuda":
        cudnn.benchmark = True
        cudnn.enabled = True
    torch.manual_seed(params.get("seed", 2))

    genotype = dict_to_genotype(genotype_dict)
    epochs = int(params.get("epochs", 100))
    init_channels = int(params.get("init_channels", 36))
    layers = int(params.get("layers", 20))
    learning_rate = float(params.get("learning_rate", 0.025))
    weight_decay = float(params.get("weight_decay", 3e-4))
    drop_path_prob = float(params.get("drop_path_prob", 0.2))
    auxiliary = bool(params.get("auxiliary", True))

    train_queue, valid_queue, in_channels = _get_eval_loaders(task.dataset, params)
    num_classes = task.dataset.num_classes if task.dataset else 10
    in_size = task.dataset.image_size if task.dataset else 32
    if hasattr(callbacks, "log"):
        callbacks.log(
            "重训评估 | 设备: %s | 通道: %s | 层数: %s | 输入: %s | 类别: %s",
            device, init_channels, layers, in_size, num_classes,
        )
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("正在构建评估网络...")

    criterion = nn.CrossEntropyLoss().to(device)
    model = NetworkCNN(
        init_channels, num_classes, layers, auxiliary, genotype,
        in_channels=in_channels, drop_path_prob=drop_path_prob, in_size=in_size,
    )
    model = model.to(device)
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("评估网络已就绪, 开始重训")

    optimizer = torch.optim.SGD(
        model.parameters(), learning_rate, momentum=0.9, weight_decay=weight_decay,
    )
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, float(epochs))

    best_acc, best_epoch = 0.0, 0
    model_rel = None
    max_batches = params.get("max_batches")
    for epoch in range(epochs):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")
        if hasattr(callbacks, "on_epoch_start"):
            callbacks.on_epoch_start(epoch + 1)

        lr = scheduler.get_last_lr()[0]
        start = time.time()
        train_loss, train_acc = _train_one_epoch(
            train_queue, model, criterion, optimizer, device, AUXILIARY_WEIGHT,
            callbacks=callbacks, max_batches=max_batches,
        )
        valid_loss, valid_acc = _infer(valid_queue, model, criterion, device, max_batches=max_batches)
        scheduler.step()

        if valid_acc > best_acc:
            best_acc = valid_acc
            best_epoch = epoch + 1
            # 最优权重即时落盘(media/nas/models/), 供前端下载复用
            model_rel = f"nas/models/task_{task.id}.pth"
            os.makedirs(os.path.join(settings.MEDIA_ROOT, "nas", "models"), exist_ok=True)
            torch.save(model.state_dict(), os.path.join(settings.MEDIA_ROOT, model_rel))

        callbacks.on_epoch(epoch + 1, {
            "train_loss": round(train_loss, 4),
            "train_acc": round(train_acc, 2),
            "val_loss": round(valid_loss, 4),
            "val_acc": round(valid_acc, 2),
            "extra": {"lr": lr, "epoch_time_s": round(time.time() - start, 1)},
        })

        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")

    # 重训后回写评估网络口径: 参数量不含辅助头, FLOPs 为 eval() 一次前向
    try:
        params_m = round(count_parameters_m(model, exclude_prefixes=("auxiliary_head",)), 2)
        flops_m = round(count_flops_m(model, (in_channels, in_size, in_size)), 2)
    except Exception:
        params_m, flops_m = None, None
    return {
        "best_acc": round(best_acc, 2),
        "best_epoch": best_epoch,
        "params_m": params_m,
        "flops_m": flops_m,
        "model_rel_path": model_rel,
    }
