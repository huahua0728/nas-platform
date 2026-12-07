# -*- coding: utf-8 -*-
"""
DrNAS 搜索网络(基于 DARTS ops.py 扩展)
核心改进:
1. Dirichlet 分布采样: 用 Dirichlet 分布替代 softmax, 解决 DARTS 的性能差距问题
2. 渐进式锐化: 训练过程中逐步降低 Dirichlet 集中度参数, 使分布从均匀趋向 one-hot

参考论文: DrNAS: Dirichlet Neural Architecture Search (ICLR 2021)
"""
import torch
import torch.nn as nn
import torch.nn.functional as F

from nas.algorithms.darts.genotypes import PRIMITIVES
from nas.algorithms.darts.ops import (
    OPS,
    ReLUConvBN,
    FactorizedReduce,
)


class MixedOp(nn.Module):
    """混合算子: 所有候选算子的加权和, 权重由 Dirichlet 采样得到"""

    def __init__(self, C, stride):
        super().__init__()
        self._ops = nn.ModuleList([OPS[primitive](C, stride, False) for primitive in PRIMITIVES])

    def forward(self, x, weights):
        return sum(w * op(x) for w, op in zip(weights, self._ops))


class Cell(nn.Module):
    """DrNAS 搜索细胞: 与 DARTS 结构相同, 但权重由 Dirichlet 采样"""

    def __init__(self, steps, multiplier, C_prev_prev, C_prev, C, reduction, reduction_prev):
        super().__init__()
        self.reduction = reduction
        self.steps = steps
        self.multiplier = multiplier

        if reduction_prev:
            self.preprocess0 = FactorizedReduce(C_prev_prev, C, affine=False)
        else:
            self.preprocess0 = ReLUConvBN(C_prev_prev, C, 1, 1, 0, affine=False)
        self.preprocess1 = ReLUConvBN(C_prev, C, 1, 1, 0, affine=False)

        self._ops = nn.ModuleList()
        for i in range(self.steps):
            for j in range(2 + i):
                stride = 2 if reduction and j < 2 else 1
                op = MixedOp(C, stride)
                self._ops.append(op)

    def forward(self, s0, s1, weights):
        s0 = self.preprocess0(s0)
        s1 = self.preprocess1(s1)

        states = [s0, s1]
        offset = 0
        for i in range(self.steps):
            edge_outs = []
            for j, state in enumerate(states):
                mixed_op = self._ops[offset + j]
                edge_w = weights[offset + j]
                edge_outs.append(mixed_op(state, edge_w))
            s = sum(edge_outs)
            offset += len(states)
            states.append(s)
        return torch.cat(states[-self.multiplier:], dim=1)


class Network(nn.Module):
    """
    DrNAS 搜索超网:
    - 使用 Dirichlet 分布采样架构权重, 而非 softmax
    - alpha 参数作为 Dirichlet 的集中度参数 (concentration parameters)
    - 支持渐进式锐化: 训练过程中逐步降低集中度使分布趋向 one-hot
    """

    def __init__(self, C, num_classes, layers, criterion, steps=4, multiplier=4,
                 stem_multiplier=3, in_channels=3, alpha_init=1.0):
        super().__init__()
        self._C = C
        self._num_classes = num_classes
        self._layers = layers
        self._criterion = criterion
        self._steps = steps
        self._multiplier = multiplier
        self._in_channels = in_channels
        self._alpha_init = alpha_init

        C_curr = stem_multiplier * C
        self.stem = nn.Sequential(
            nn.Conv2d(in_channels, C_curr, 3, padding=1, bias=False),
            nn.BatchNorm2d(C_curr),
        )

        C_prev_prev, C_prev, C_curr = C_curr, C_curr, C
        self.cells = nn.ModuleList()
        reduction_prev = False
        for i in range(layers):
            if i in [layers // 3, 2 * layers // 3]:
                C_curr *= 2
                reduction = True
            else:
                reduction = False
            cell = Cell(steps, multiplier, C_prev_prev, C_prev, C_curr, reduction, reduction_prev)
            reduction_prev = reduction
            self.cells.append(cell)
            C_prev_prev, C_prev = C_prev, multiplier * C_curr

        self.global_pooling = nn.AdaptiveAvgPool2d(1)
        self.classifier = nn.Linear(C_prev, num_classes)

        self._initialize_alphas()
        self._progressive_sharpening_step = 0

    def _initialize_alphas(self):
        """初始化架构参数 alpha: 作为 Dirichlet 集中度参数, 初始为均匀分布"""
        k = sum(1 for i in range(self._steps) for n in range(2 + i))
        num_ops = len(PRIMITIVES)
        self.alphas_normal = nn.Parameter(torch.ones(k, num_ops) * self._alpha_init)
        self.alphas_reduce = nn.Parameter(torch.ones(k, num_ops) * self._alpha_init)
        self._arch_parameters = [self.alphas_normal, self.alphas_reduce]

    def arch_parameters(self):
        return self._arch_parameters

    def _sample_dirichlet(self, alphas):
        """
        从 Dirichlet 分布采样架构权重
        使用重参数化技巧: Gamma 采样 -> 归一化
        alpha > 0 是 Dirichlet 的集中度参数
        """
        alphas_pos = F.softplus(alphas) + 1e-6
        gamma_samples = torch.distributions.Gamma(alphas_pos, torch.ones_like(alphas_pos)).rsample()
        weights = gamma_samples / gamma_samples.sum(dim=-1, keepdim=True)
        return weights

    def get_arch_weights(self, use_sampling=True):
        """
        获取架构权重
        use_sampling=True: 从 Dirichlet 采样(训练时)
        use_sampling=False: 使用期望值(推理/离散化时)
        """
        if use_sampling and self.training:
            normal_weights = self._sample_dirichlet(self.alphas_normal)
            reduce_weights = self._sample_dirichlet(self.alphas_reduce)
        else:
            normal_weights = F.softmax(self.alphas_normal, dim=-1)
            reduce_weights = F.softmax(self.alphas_reduce, dim=-1)
        return normal_weights, reduce_weights

    def progressive_sharpening(self, epoch, total_epochs):
        """
        渐进式锐化: 随训练进度逐步降低集中度参数
        使 Dirichlet 分布从均匀趋向 one-hot, 帮助收敛到离散架构
        """
        progress = epoch / max(total_epochs, 1)
        scale = max(0.1, 1.0 - progress * 0.9)
        with torch.no_grad():
            self.alphas_normal.data.mul_(scale).add_(1 - scale)
            self.alphas_reduce.data.mul_(scale).add_(1 - scale)
        self._progressive_sharpening_step += 1

    def forward(self, input, use_sampling=True):
        s0 = s1 = self.stem(input)
        normal_weights, reduce_weights = self.get_arch_weights(use_sampling)
        for i, cell in enumerate(self.cells):
            weights = reduce_weights if cell.reduction else normal_weights
            s0, s1 = s1, cell(s0, s1, weights)
        out = self.global_pooling(s1)
        logits = self.classifier(out.view(out.size(0), -1))
        return logits

    def _loss(self, input, target):
        logits = self(input)
        return self._criterion(logits, target)

    def new(self):
        """构造一个同结构的空网络(二阶近似时用于展开模型)"""
        model_new = Network(
            self._C, self._num_classes, self._layers, self._criterion,
            steps=self._steps, multiplier=self._multiplier,
            in_channels=self._in_channels, alpha_init=self._alpha_init,
        )
        return model_new

    def genotype(self):
        """从 alpha 中离散化出最终架构(使用期望值而非采样)"""
        from nas.algorithms.darts.genotypes import alphas_to_genotype

        normal_weights = F.softmax(self.alphas_normal, dim=-1).data.cpu().numpy()
        reduce_weights = F.softmax(self.alphas_reduce, dim=-1).data.cpu().numpy()
        return alphas_to_genotype(
            normal_weights, reduce_weights,
            steps=self._steps, multiplier=self._multiplier,
        )
