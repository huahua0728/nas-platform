# -*- coding: utf-8 -*-
"""
零成本代理(Zero-Cost Proxy)公共实现: SynFlow / NASWOT / SNIP / GraSP

四种代理均不做任何训练, 在随机初始化的派生网络上直接计算架构分数:
- SynFlow: 全 1 输入下的突触流守恒分数, 完全不需要数据
- NASWOT: 单 batch ReLU 激活模式的核矩阵 logdet, 衡量激活多样性
- SNIP:   单 batch 损失梯度与权重乘积的绝对值和(连接敏感度)
- GraSP:  单 batch Hessian-梯度积, 衡量剪枝后梯度流保持能力

搜索流程: 随机采样 num_samples 个 Genotype -> 构建派生网络 -> 打分 -> 取最高分。
分数仅用于架构排序, 不是精度; 最终性能需通过重训评估验证。
"""
import time

import numpy as np
import torch
import torch.nn as nn

from nas.algorithms.protocol import TaskCancelled
from nas.algorithms.darts.eval_model import NetworkCNN, measure_derived_network
from nas.algorithms.darts.genotypes import genotype_to_dict
from nas.algorithms.darts.train import _resolve_device
from nas.algorithms.rsps.genotype_utils import sample_random_genotype
from nas.datasets import get_search_loaders

ZERO_COST_PARAM_DEFAULTS = {
    "num_samples": 20,
    "init_channels": 8,
    "layers": 4,
    "batch_size": 64,
    "seed": 2,
    "device": "auto",
}


def merge_zero_cost_params(params, algorithm=None):
    merged = dict(ZERO_COST_PARAM_DEFAULTS)
    if algorithm is not None:
        db_defaults = getattr(algorithm, "default_params", None) or {}
        if isinstance(db_defaults, dict):
            merged.update(db_defaults)
    merged.update(params or {})
    return merged


def build_candidate_network(genotype, init_channels, layers, num_classes, in_channels, in_size, device):
    """按 Genotype 构建随机初始化的派生网络(无辅助头/无 DropPath), 供零成本打分"""
    model = NetworkCNN(
        init_channels, num_classes, layers, False, genotype,
        in_channels=in_channels, drop_path_prob=0.0, in_size=in_size,
    )
    # eval 模式: BN 使用初始 running stats, 避免单 batch 统计量干扰代理分数
    model.eval()
    return model.to(device)


def synflow_score(model, inputs=None, targets=None, criterion=None, in_size=32):
    """
    SynFlow (NeurIPS 2020): 迭代突触流守恒的零数据代理。
    将权重取绝对值后用全 1 输入前向, 输出求和反传, 分数 = sum |grad * weight|。
    """
    device = next(model.parameters()).device
    params = [p for p in model.parameters() if p.requires_grad]
    # 记录原始符号, 打分后恢复, 保证网络状态不被污染
    signs = [p.detach().sign() for p in params]
    for p in params:
        p.data.abs_()
    model.zero_grad(set_to_none=True)
    in_channels = model.stem[0].in_channels
    x = torch.ones(1, in_channels, int(in_size), int(in_size), device=device)
    logits, _ = model(x)
    logits.sum().backward()
    score = sum((p.grad * p).abs().sum().item() for p in params if p.grad is not None)
    for p, s in zip(params, signs):
        p.data.mul_(s)
    model.zero_grad(set_to_none=True)
    return float(score)


def naswot_score(model, inputs, targets=None, criterion=None, in_size=32):
    """
    NASWOT (ICML 2021): 单 batch 前向, 收集各 ReLU 层的二值激活码,
    分数 = 各层 Hamming 距离核矩阵的 log|det| 之和, 越大表示激活模式越多样。
    """
    codes = []
    hooks = []

    def _hook(_module, _args, output):
        codes.append((output.detach() > 0).flatten(1).float())

    for module in model.modules():
        if isinstance(module, nn.ReLU):
            hooks.append(module.register_forward_hook(_hook))
    try:
        with torch.no_grad():
            model(inputs)
    finally:
        for h in hooks:
            h.remove()

    n = inputs.size(0)
    eye = torch.eye(n, device=inputs.device)
    score = 0.0
    for code in codes:
        if code.size(1) == 0:
            continue
        # 归一化 Hamming 距离矩阵, 加微小对角项保证可逆
        kernel = torch.cdist(code, code, p=1) / code.size(1) + 1e-6 * eye
        _, logabsdet = torch.linalg.slogdet(kernel)
        score += logabsdet.item()
    return float(score)


def snip_score(model, inputs, targets, criterion, in_size=32):
    """SNIP (ICLR 2019): 单 batch 连接敏感度, 分数 = sum |grad * weight|"""
    model.zero_grad(set_to_none=True)
    logits, _ = model(inputs)
    loss = criterion(logits, targets)
    loss.backward()
    score = sum((p.grad * p).abs().sum().item() for p in model.parameters() if p.grad is not None)
    model.zero_grad(set_to_none=True)
    return float(score)


def grasp_score(model, inputs, targets, criterion, in_size=32):
    """
    GraSP (ICLR 2020): 保持梯度流的零成本代理。
    分数 = -sum(weight * Hg), Hg 为 Hessian-梯度积;
    利用 d(||g||^2)/dw = 2Hg 通过二阶自动微分获得(常数因子不影响排序)。
    """
    params = [p for p in model.parameters() if p.requires_grad]
    model.zero_grad(set_to_none=True)
    logits, _ = model(inputs)
    loss = criterion(logits, targets)
    grads = torch.autograd.grad(loss, params, create_graph=True)
    g = torch.cat([t.reshape(-1) for t in grads])
    hg = torch.autograd.grad(g @ g, params, allow_unused=True)
    score = -sum((p * h).sum().item() for p, h in zip(params, hg) if h is not None)
    model.zero_grad(set_to_none=True)
    return float(score)


def run_zero_cost_search(task, params, callbacks, *, algorithm_code, score_name, score_fn, needs_data=True):
    """
    零成本代理通用搜索驱动: 采样 -> 建网 -> 打分 -> 选最优。
    :return: dict(genotype, best_acc, best_epoch, params_m, flops_m, samples_evaluated, sample_history, score_name)
             best_acc 字段存放代理分数(非精度), 供平台曲线/柱状图复用展示。
    """
    algorithm = getattr(task, "algorithm", None)
    params = merge_zero_cost_params(params, algorithm)

    device = _resolve_device(params)
    seed = int(params.get("seed", 2))
    torch.manual_seed(seed)
    np.random.seed(seed)
    rng = np.random.default_rng(seed)

    num_samples = int(params.get("num_samples", 20))
    init_channels = int(params.get("init_channels", 8))
    layers = int(params.get("layers", 4))

    train_queue, valid_queue, in_channels = get_search_loaders(task.dataset, params)
    num_classes = task.dataset.num_classes if task.dataset else 10
    in_size = task.dataset.image_size if task.dataset else 32

    if hasattr(callbacks, "log"):
        callbacks.log(
            "%s | 设备:%s | 候选:%s个 | 通道:%s | 层数:%s | 无需训练",
            algorithm_code, device, num_samples, init_channels, layers,
        )
    if hasattr(callbacks, "heartbeat"):
        callbacks.heartbeat("正在准备零成本代理评估...")

    criterion = nn.CrossEntropyLoss().to(device)
    batch_x = batch_y = None
    if needs_data:
        # 数据依赖型代理(NASWOT/SNIP/GraSP)固定使用同一个 batch, 保证候选间可比
        batch_x, batch_y = next(iter(valid_queue))
        batch_x = batch_x.to(device)
        batch_y = batch_y.to(device)

    best_genotype = None
    best_score = float("-inf")
    best_epoch = 0
    sample_history = []

    for sample_idx in range(num_samples):
        if callbacks.is_cancelled():
            raise TaskCancelled("任务已被取消")
        if hasattr(callbacks, "on_epoch_start"):
            callbacks.on_epoch_start(sample_idx + 1)

        genotype = sample_random_genotype(steps=4, multiplier=4, rng=rng)
        start = time.time()
        model = build_candidate_network(
            genotype, init_channels, layers, num_classes, in_channels, in_size, device,
        )
        score = float(score_fn(model, batch_x, batch_y, criterion, in_size))
        del model
        if device.type == "cuda":
            torch.cuda.empty_cache()

        is_best = score > best_score
        sample_history.append({
            "sample": sample_idx + 1,
            "step": sample_idx + 1,
            "val_acc": round(score, 4),
            "score": round(score, 4),
            "is_best": is_best,
        })
        if is_best:
            best_score = score
            best_genotype = genotype
            best_epoch = sample_idx + 1

        callbacks.on_epoch(sample_idx + 1, {
            "train_loss": None,
            "train_acc": None,
            "val_loss": None,
            # 平台曲线/柱状图复用 val_acc 字段展示代理分数, 用 note 标明非精度
            "val_acc": round(score, 4),
            "extra": {
                "phase": "sample",
                "sample_idx": sample_idx + 1,
                "num_samples": num_samples,
                "score": round(score, 4),
                "score_name": score_name,
                "val_acc_note": "零成本代理分数(非精度)",
                "epoch_time_s": round(time.time() - start, 1),
                "genotype": genotype_to_dict(genotype),
                "is_best": is_best,
            },
        })

    if best_genotype is None:
        best_genotype = sample_random_genotype(steps=4, multiplier=4, rng=rng)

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
        "best_acc": round(best_score, 4),
        "best_epoch": best_epoch,
        "params_m": stats["params_m"],
        "flops_m": stats.get("flops_m"),
        "samples_evaluated": num_samples,
        "sample_history": sample_history,
        "score_name": score_name,
    }