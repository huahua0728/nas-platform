# -*- coding: utf-8 -*-
"""
DARTS 搜索训练主循环(适配自 quark0/darts train_search.py)
核心思想: 交替优化
- 在训练集上更新网络权重w (SGD)
- 在验证集上更新架构参数alpha (Architect, Adam)
每轮结束后通过回调上报指标, 并检查任务是否被取消
"""
import os
import platform
import time

import numpy as np
import torch
import torch.backends.cudnn as cudnn
import torch.nn as nn
import torch.nn.functional as F
import torch.utils
import torchvision.datasets as dset
import torchvision.transforms as transforms

from application import settings as app_settings

from .architect import Architect
from .genotypes import PRIMITIVES, alphas_to_genotype_dict
from .ops import Network
from .eval_model import measure_derived_network
from .utils import AvgrageMeter, Cutout, accuracy

# CIFAR-10 归一化均值/方差(DARTS官方使用值)
CIFAR_MEAN = (0.49139968, 0.48215827, 0.44653124)
CIFAR_STD = (0.24703233, 0.24348505, 0.26158768)
# MNIST 归一化参数
MNIST_MEAN = (0.1307,)
MNIST_STD = (0.3081,)

# 各数据集的构建方式: code -> (torchvision数据集类, 输入通道数, 训练/验证transform构建函数)
DATASET_BUILDERS = {}


def _build_cifar10(root, params):
    train_transform = transforms.Compose([
        transforms.RandomCrop(32, padding=4),
        transforms.RandomHorizontalFlip(),
        transforms.ToTensor(),
        transforms.Normalize(CIFAR_MEAN, CIFAR_STD),
    ])
    if params.get("cutout", True):
        train_transform.transforms.append(Cutout(params.get("cutout_length", 16)))
    valid_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(CIFAR_MEAN, CIFAR_STD),
    ])
    train_data = dset.CIFAR10(root=root, train=True, download=True, transform=train_transform)
    valid_data = dset.CIFAR10(root=root, train=True, download=True, transform=valid_transform)
    return train_data, valid_data, 3


def _build_mnist(root, params):
    # MNIST为灰度图, 不做随机裁剪/翻转/cutout
    base_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(MNIST_MEAN, MNIST_STD),
    ])
    train_data = dset.MNIST(root=root, train=True, download=True, transform=base_transform)
    valid_data = dset.MNIST(root=root, train=True, download=True, transform=base_transform)
    return train_data, valid_data, 1


DATASET_BUILDERS = {
    "cifar10": _build_cifar10,
    "mnist": _build_mnist,
}


class TaskCancelled(Exception):
    """任务被用户取消时抛出"""


def _alpha_snapshot(model):
    """
    架构参数快照: 每条边对候选算子的softmax概率(每轮存一份, 供前端绘制演化热力图)
    结构: {ops: 算子名列表, normal: 14x8矩阵, reduce: 14x8矩阵}
    """
    with torch.no_grad():
        normal = F.softmax(model.alphas_normal, dim=-1).cpu().numpy()
        reduce_ = F.softmax(model.alphas_reduce, dim=-1).cpu().numpy()
    return {
        "ops": list(PRIMITIVES),
        "normal": np.round(normal, 4).tolist(),
        "reduce": np.round(reduce_, 4).tolist(),
        "genotype": alphas_to_genotype_dict(normal, reduce_),
    }


def _resolve_device(params):
    """
    解析计算设备: 参数device支持 auto/cuda/mps/cpu
    - auto(默认): CUDA优先; MPS仅在Apple Silicon(arm64)启用(Intel Mac的Metal显存受限易OOM); 否则CPU
    - cuda/mps: 用户显式指定, 不可用时直接报错(避免静默降级导致误判性能)
    """
    choice = str(params.get("device", "auto")).lower()
    if choice == "cuda":
        if not torch.cuda.is_available():
            raise ValueError("参数[计算设备]=cuda, 但当前环境CUDA不可用")
        return torch.device("cuda")
    if choice == "mps":
        mps = getattr(torch.backends, "mps", None)
        if not (mps and mps.is_available()):
            raise ValueError("参数[计算设备]=mps, 但当前环境MPS不可用")
        return torch.device("mps")
    if choice == "cpu":
        return torch.device("cpu")
    if choice != "auto":
        raise ValueError(f"参数[计算设备]取值无效: {choice}, 可选 auto/cuda/mps/cpu")
    if torch.cuda.is_available():
        return torch.device("cuda")
    if (
        platform.machine() == "arm64"
        and getattr(torch.backends, "mps", None)
        and torch.backends.mps.is_available()
    ):
        return torch.device("mps")
    return torch.device("cpu")


def _get_data_loaders(dataset, params, data_root):
    """构建数据加载器: 训练集按train_portion切分为 训练/验证(DARTS标准做法)"""
    code = dataset.code if dataset else "cifar10"
    builder = DATASET_BUILDERS.get(code)
    if not builder:
        raise ValueError(f"数据集 [{code}] 暂不支持, 可选: {list(DATASET_BUILDERS.keys())}")

    # 数据目录: 优先用数据集记录中的path, 否则默认 backend/data/<code> (自动下载)
    root = dataset.path if dataset and dataset.path else os.path.join(app_settings.BASE_DIR, "data", code)
    os.makedirs(root, exist_ok=True)

    train_data, valid_data, in_channels = builder(root, params)

    num_train = len(train_data)
    indices = list(range(num_train))
    split = int(np.floor(params.get("train_portion", 0.5) * num_train))

    batch_size = params.get("batch_size", 96)
    train_queue = torch.utils.data.DataLoader(
        train_data, batch_size=batch_size,
        sampler=torch.utils.data.sampler.SubsetRandomSampler(indices[:split]),
        pin_memory=False, num_workers=0,
    )
    valid_queue = torch.utils.data.DataLoader(
        valid_data, batch_size=batch_size,
        sampler=torch.utils.data.sampler.SubsetRandomSampler(indices[split:]),
        pin_memory=False, num_workers=0,
    )
    return train_queue, valid_queue, in_channels


def _train_one_epoch(train_queue, valid_queue, model, architect, criterion, optimizer, device, lr,
                     callbacks=None, max_batches=None, unrolled=True):
    """一个epoch: 每个batch先用验证集更新alpha, 再用训练集更新w
    max_batches: 限制本epoch最多训练多少个batch(CPU快速验证用)
    callbacks: 每5个batch检查一次任务是否被取消, 保证取消能及时响应
    unrolled: True=二阶近似(精度高, 每batch需额外前向/反向各一次); False=一阶近似(约快一倍)
    """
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

        # 取一个验证batch用于架构更新(验证集遍历完后重新开始)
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
    """验证集评估(max_batches用于CPU快速验证时限制评估batch数)"""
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
    DARTS搜索入口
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
    # 一阶近似开关: 默认False(二阶, DARTS论文标准); 开启后省去虚拟权重更新与隐式梯度, CPU上约提速一倍
    unrolled = not bool(params.get("first_order", False))

    train_queue, valid_queue, in_channels = _get_data_loaders(task.dataset, params, None)
    num_classes = task.dataset.num_classes if task.dataset else 10
    if hasattr(callbacks, "log"):
        callbacks.log(
            "计算设备: %s | 近似方式: %s | 输入通道: %s | 类别数: %s",
            device, "二阶" if unrolled else "一阶", in_channels, num_classes,
        )
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("正在构建搜索网络...")

    criterion = nn.CrossEntropyLoss().to(device)
    model = Network(init_channels, num_classes, layers, criterion, in_channels=in_channels)
    model = model.to(device)
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("搜索网络已就绪, 开始训练")

    architect = Architect(model, params, device)
    optimizer = torch.optim.SGD(
        model.parameters(), learning_rate,
        momentum=momentum, weight_decay=weight_decay,
    )
    # DARTS官方使用余弦退火学习率
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(optimizer, float(epochs), eta_min=0.001)

    best_acc, best_epoch = 0.0, 0
    for epoch in range(epochs):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")
        if hasattr(callbacks, "on_epoch_start"):
            callbacks.on_epoch_start(epoch + 1)

        lr = scheduler.get_last_lr()[0]
        start = time.time()
        max_batches = params.get("max_batches")
        train_loss, train_acc = _train_one_epoch(
            train_queue, valid_queue, model, architect, criterion, optimizer, device, lr,
            callbacks=callbacks, max_batches=max_batches, unrolled=unrolled,
        )
        valid_loss, valid_acc = _infer(valid_queue, model, criterion, device, max_batches=max_batches)
        scheduler.step()

        if valid_acc > best_acc:
            best_acc = valid_acc
            best_epoch = epoch + 1

        # 上报本轮指标(写NasMetric + 更新任务进度); alphas快照供前端绘制架构演化热力图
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
    # 参数量/FLOPs 按派生网络(搜索配置)统计, 不是搜索期超网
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
