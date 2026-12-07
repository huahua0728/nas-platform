# -*- coding: utf-8 -*-
"""
PC-DARTS 搜索网络(基于 DARTS ops.py 扩展)
核心改进:
1. 部分连接(Partial Connection): 每个中间节点只从 k 个前驱中采样, 减少内存开销
2. 边归一化(Edge Normalization): 对架构参数增加额外的边级 softmax 归一化

参考论文: PC-DARTS: Partial Channel Connections for Memory-Efficient Differentiable Architecture Search (ICLR 2020)
"""
import torch
import torch.nn as nn
import torch.nn.functional as F

from nas.algorithms.darts.genotypes import PRIMITIVES
from nas.algorithms.darts.ops import (
    OPS,
    ReLUConvBN,
    DilConv,
    SepConv,
    Identity,
    Zero,
    FactorizedReduce,
)


class MixedOp(nn.Module):
    """混合算子: 所有候选算子的加权和, 支持通道采样(部分连接)"""

    def __init__(self, C, stride, k=4):
        super().__init__()
        self.k = k
        # 部分连接: 候选算子按 C//k 个采样通道构建, 与 forward 的采样数保持一致
        self._C_pc = max(1, C // k) if k < C else C
        self._ops = nn.ModuleList([OPS[primitive](self._C_pc, stride, False) for primitive in PRIMITIVES])

    def forward(self, x, weights):
        if self.k < x.size(1):
            channels = x.size(1)
            indices = torch.randperm(channels)[:channels // self.k]
            x_sampled = x[:, indices, :, :]
            out = sum(w * op(x_sampled) for w, op in zip(weights, self._ops))
            # stride=2 算子会减半特征图, 回填零张量须按 out 的空间尺寸创建
            out_full = torch.zeros(x.size(0), channels, out.size(2), out.size(3), device=x.device, dtype=x.dtype)
            out_full[:, indices, :, :] = out
            return out_full
        return sum(w * op(x) for w, op in zip(weights, self._ops))


class Cell(nn.Module):
    """
    PC-DARTS 搜索细胞: 
    - 部分连接: 每个中间节点只从 k 个前驱中随机采样
    - 边归一化: 对每条边的权重进行额外归一化
    """

    def __init__(self, steps, multiplier, C_prev_prev, C_prev, C, reduction, reduction_prev, k=4):
        super().__init__()
        self.reduction = reduction
        self.steps = steps
        self.multiplier = multiplier
        self.k = k

        if reduction_prev:
            self.preprocess0 = FactorizedReduce(C_prev_prev, C, affine=False)
        else:
            self.preprocess0 = ReLUConvBN(C_prev_prev, C, 1, 1, 0, affine=False)
        self.preprocess1 = ReLUConvBN(C_prev, C, 1, 1, 0, affine=False)

        self._ops = nn.ModuleList()
        self._edge_indices = []
        for i in range(self.steps):
            for j in range(2 + i):
                stride = 2 if reduction and j < 2 else 1
                op = MixedOp(C, stride, k=k)
                self._ops.append(op)
                self._edge_indices.append((i, j))

    def forward(self, s0, s1, weights, edge_weights=None):
        s0 = self.preprocess0(s0)
        s1 = self.preprocess1(s1)

        states = [s0, s1]
        offset = 0
        for i in range(self.steps):
            num_inputs = 2 + i
            if self.k < num_inputs:
                selected = torch.randperm(num_inputs)[:self.k].tolist()
            else:
                selected = list(range(num_inputs))

            s = 0
            for idx, j in enumerate(selected):
                edge_idx = offset + j
                w = weights[edge_idx]
                if edge_weights is not None:
                    w = w * edge_weights[edge_idx]
                state = states[j]
                s = s + self._ops[edge_idx](state, w)
            
            offset += num_inputs
            states.append(s)
        return torch.cat(states[-self.multiplier:], dim=1)


class Network(nn.Module):
    """
    PC-DARTS 搜索超网: 
    - 继承 DARTS 的 layers/cell 结构
    - 增加边归一化参数 beta
    - 支持部分连接 k 参数
    """

    def __init__(self, C, num_classes, layers, criterion, steps=4, multiplier=4, 
                 stem_multiplier=3, in_channels=3, k=4):
        super().__init__()
        self._C = C
        self._num_classes = num_classes
        self._layers = layers
        self._criterion = criterion
        self._steps = steps
        self._multiplier = multiplier
        self._in_channels = in_channels
        self._k = k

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
            cell = Cell(steps, multiplier, C_prev_prev, C_prev, C_curr, reduction, reduction_prev, k=k)
            reduction_prev = reduction
            self.cells.append(cell)
            C_prev_prev, C_prev = C_prev, multiplier * C_curr

        self.global_pooling = nn.AdaptiveAvgPool2d(1)
        self.classifier = nn.Linear(C_prev, num_classes)

        self._initialize_alphas()

    def _initialize_alphas(self):
        """初始化架构参数 alpha 和边归一化参数 beta"""
        k = sum(1 for i in range(self._steps) for n in range(2 + i))
        num_ops = len(PRIMITIVES)
        self.alphas_normal = nn.Parameter(1e-3 * torch.randn(k, num_ops))
        self.alphas_reduce = nn.Parameter(1e-3 * torch.randn(k, num_ops))
        self.betas_normal = nn.Parameter(torch.ones(k))
        self.betas_reduce = nn.Parameter(torch.ones(k))
        self._arch_parameters = [self.alphas_normal, self.alphas_reduce, self.betas_normal, self.betas_reduce]

    def arch_parameters(self):
        return self._arch_parameters[:2]

    def edge_parameters(self):
        return self._arch_parameters[2:]

    def _get_edge_weights(self, betas):
        """边归一化: 对 beta 做 softmax 得到边级权重"""
        return F.softmax(betas, dim=0)

    def forward(self, input):
        s0 = s1 = self.stem(input)
        for i, cell in enumerate(self.cells):
            if cell.reduction:
                weights = F.softmax(self.alphas_reduce, dim=-1)
                edge_weights = self._get_edge_weights(self.betas_reduce)
            else:
                weights = F.softmax(self.alphas_normal, dim=-1)
                edge_weights = self._get_edge_weights(self.betas_normal)
            s0, s1 = s1, cell(s0, s1, weights, edge_weights)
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
            in_channels=self._in_channels, k=self._k,
        )
        return model_new

    def genotype(self):
        """从 alpha 中离散化出最终架构(与 DARTS 相同逻辑)"""
        from nas.algorithms.darts.genotypes import alphas_to_genotype

        return alphas_to_genotype(
            F.softmax(self.alphas_normal, dim=-1).data.cpu().numpy(),
            F.softmax(self.alphas_reduce, dim=-1).data.cpu().numpy(),
            steps=self._steps,
            multiplier=self._multiplier,
        )
