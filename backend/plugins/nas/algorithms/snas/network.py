# -*- coding: utf-8 -*-
"""SNAS 搜索超网: 在 DARTS 搜索空间上用 Gumbel-Softmax 采样架构"""
import torch
import torch.nn.functional as F

from nas.algorithms.darts.ops import Network


def gumbel_softmax(logits, tau=1.0, hard=True, dim=-1, eps=1e-10):
    """Concrete/Gumbel-Softmax 采样; hard=True 时使用 straight-through 估计器"""
    gumbels = -torch.empty_like(logits).exponential_().clamp(min=eps).log()
    y_soft = F.softmax((logits + gumbels) / tau, dim=dim)
    if not hard:
        return y_soft
    index = y_soft.max(dim=dim, keepdim=True)[1]
    y_hard = torch.zeros_like(logits).scatter_(dim, index, 1.0)
    return y_hard - y_soft.detach() + y_soft


class SnasNetwork(Network):
    """
    SNAS 超网: 训练时用 Gumbel-Softmax 随机采样离散架构; 验证/离散化时用 softmax 混合。
    """

    def forward(self, input, temperature=None):
        s0 = s1 = self.stem(input)
        for i, cell in enumerate(self.cells):
            alphas = self.alphas_reduce if cell.reduction else self.alphas_normal
            if temperature is None:
                weights = F.softmax(alphas, dim=-1)
            else:
                weights = gumbel_softmax(alphas, tau=float(temperature), hard=True)
            s0, s1 = s1, cell(s0, s1, weights)
        out = self.global_pooling(s1)
        return self.classifier(out.view(out.size(0), -1))

    def new(self):
        model_new = SnasNetwork(
            self._C,
            self._num_classes,
            self._layers,
            self._criterion,
            steps=self._steps,
            multiplier=self._multiplier,
            in_channels=self._in_channels,
        )
        return model_new
