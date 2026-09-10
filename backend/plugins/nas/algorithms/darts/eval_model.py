# -*- coding: utf-8 -*-
"""
DARTS 派生评估网络(适配自 quark0/darts cnn/model.py)
搜索阶段产出genotype后, 按该架构构建固定连接的"派生网络"从头重训, 得到最终精度
- Cell: 每条边使用genotype指定的单一算子(区别于搜索期的混合算子)
- NetworkCNN: 带辅助分类头(auxiliary)与DropPath正则, 论文标准评估配置
"""
import numpy as np
import torch
import torch.nn as nn

from .genotypes import Genotype
from .ops import OPS, FactorizedReduce, ReLUConvBN


class DropPath(nn.Module):
    """随机深度: 训练时按概率p整样本丢弃, 推理原样输出"""

    def __init__(self, p=0.0):
        super().__init__()
        self.p = p

    def forward(self, x):
        if not self.training or self.p <= 0:
            return x
        mask = x.new_empty(x.size(0), 1, 1, 1).bernoulli_(1 - self.p)
        return x * mask / (1 - self.p)


class Cell(nn.Module):
    """派生细胞: 按genotype的固定(op, 输入节点)对构建, 每个中间节点=两条入边输出之和"""

    def __init__(self, genotype, C_prev_prev, C_prev, C, reduction, reduction_prev):
        super().__init__()
        if reduction_prev:
            self.preprocess0 = FactorizedReduce(C_prev_prev, C)
        else:
            self.preprocess0 = ReLUConvBN(C_prev_prev, C, 1, 1, 0)
        self.preprocess1 = ReLUConvBN(C_prev, C, 1, 1, 0)

        gene = genotype.reduce if reduction else genotype.normal
        self._steps = len(gene) // 2
        self._concat = list(genotype.reduce_concat if reduction else genotype.normal_concat)
        self._multiplier = len(self._concat)

        self._ops = nn.ModuleList()
        self._indices = []
        for name, index in gene:
            # reduce细胞中来自前两个输入(分辨率更高)的边需要stride=2降采样
            stride = 2 if reduction and index < 2 else 1
            self._ops.append(OPS[name](C, stride, True))
            self._indices.append(index)

    def forward(self, s0, s1, drop_path_prob):
        s0 = self.preprocess0(s0)
        s1 = self.preprocess1(s1)

        states = [s0, s1]
        for i in range(self._steps):
            h1 = states[self._indices[2 * i]]
            h2 = states[self._indices[2 * i + 1]]
            op1 = self._ops[2 * i]
            op2 = self._ops[2 * i + 1]
            h1 = op1(h1)
            h2 = op2(h2)
            # 训练时按线性增长的概率施加DropPath
            if self.training and drop_path_prob > 0:
                h1 = DropPath(drop_path_prob)(h1)
                h2 = DropPath(drop_path_prob)(h2)
            states.append(h1 + h2)
        return torch.cat([states[i] for i in self._concat], dim=1)


class NetworkCNN(nn.Module):
    """派生网络: stem + layers个细胞 + 辅助分类头 + 全局池化分类头"""

    def __init__(self, C, num_classes, layers, auxiliary, genotype, in_channels=3,
                 stem_multiplier=3, drop_path_prob=0.2, in_size=32):
        super().__init__()
        self._C = C
        self._num_classes = num_classes
        self._layers = layers
        self._auxiliary = auxiliary
        self._drop_path_prob = drop_path_prob
        self._in_channels = in_channels

        C_curr = stem_multiplier * C
        self.stem = nn.Sequential(
            nn.Conv2d(in_channels, C_curr, 3, padding=1, bias=False),
            nn.BatchNorm2d(C_curr),
        )

        C_prev_prev, C_prev, C_curr = C_curr, C_curr, C
        self.cells = nn.ModuleList()
        reduction_prev = False
        spatial = in_size
        aux_size = in_size
        self._auxiliary_layer_index = layers * 2 // 3
        for i in range(layers):
            if i in [layers // 3, 2 * layers // 3]:
                C_curr *= 2
                reduction = True
                spatial //= 2
            else:
                reduction = False
            if i == self._auxiliary_layer_index:
                aux_size = spatial
            cell = Cell(genotype, C_prev_prev, C_prev, C_curr, reduction, reduction_prev)
            reduction_prev = reduction
            self.cells.append(cell)
            C_prev_prev, C_prev = C_prev, cell._multiplier * C_curr

        self.global_pooling = nn.AdaptiveAvgPool2d(1)
        self.classifier = nn.Linear(C_prev, num_classes)

        # 辅助分类头: 位于2/3深度处, 训练时以0.4权重参与损失, 提升梯度传播
        # 特征图>=8时用论文标准结构(pool5s3+两级卷积); 小尺寸配置退化为全局池化+全连接, 保证任意规模可跑
        if auxiliary:
            if aux_size >= 8:
                self.auxiliary_head = nn.Sequential(
                    nn.ReLU(inplace=False),
                    nn.AvgPool2d(5, stride=3, padding=0, count_include_pad=False),
                    nn.Conv2d(C_prev_prev, 128, 1, bias=False),
                    nn.BatchNorm2d(128),
                    nn.ReLU(inplace=False),
                    nn.Conv2d(128, 768, 2, bias=False),
                    nn.BatchNorm2d(768),
                    nn.ReLU(inplace=False),
                    nn.AdaptiveAvgPool2d(1),
                    nn.Flatten(),
                    nn.Linear(768, num_classes),
                )
            else:
                self.auxiliary_head = nn.Sequential(
                    nn.ReLU(inplace=False),
                    nn.AdaptiveAvgPool2d(1),
                    nn.Flatten(),
                    nn.Linear(C_prev_prev, num_classes),
                )
        else:
            self.auxiliary_head = None

    def forward(self, input):
        logits_aux = None
        s0 = s1 = self.stem(input)
        # DropPath概率随深度线性增长: 0 -> drop_path_prob
        probs = np.linspace(0, self._drop_path_prob, len(self.cells))
        for i, cell in enumerate(self.cells):
            s0, s1 = s1, cell(s0, s1, probs[i])
            if self._auxiliary and self.training and i == self._auxiliary_layer_index:
                logits_aux = self.auxiliary_head(s1)
        out = self.global_pooling(s1)
        logits = self.classifier(out.view(out.size(0), -1))
        return logits, logits_aux


def measure_derived_network(genotype, *, init_channels, layers, num_classes, in_channels, in_size):
    """
    按 genotype 构建派生网络, 统计架构参数量与一次前向计算量(不含辅助头, 推理口径)
    :return: dict(params_m, flops_m), 单位分别为百万参数 / MFLOPs
    """
    from .genotypes import Genotype, dict_to_genotype
    from .utils import count_flops_m, count_parameters_m

    if not isinstance(genotype, Genotype):
        genotype = dict_to_genotype(genotype)
    in_size = int(in_size or 32)
    model = NetworkCNN(
        init_channels, num_classes, layers, False, genotype,
        in_channels=in_channels, drop_path_prob=0.0, in_size=in_size,
    )
    model.eval()
    return {
        "params_m": round(count_parameters_m(model), 2),
        "flops_m": round(count_flops_m(model, (in_channels, in_size, in_size)), 2),
    }
