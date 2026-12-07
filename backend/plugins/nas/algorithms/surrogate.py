# -*- coding: utf-8 -*-
"""
预测器/贝叶斯搜索共享代理模型: Genotype 编码、高斯过程、EI 采集函数、MLP 集成预测器
供 gp_bo / bananas / npenas 三个算法复用
"""
import math

import numpy as np
import torch
import torch.nn as nn

from nas.algorithms.darts.genotypes import PRIMITIVES


def encode_genotype(genotype, steps=4):
    """
    路径式 one-hot 编码: normal/reduce 每个细胞中每条候选边 (i, j)
    对被选算子做 one-hot, 未选中的边落在 none 维。
    维度固定 = 2 * sum(i+2 for i in range(steps)) * len(PRIMITIVES), 与具体架构无关
    """
    vec = []
    for gene in (genotype.normal, genotype.reduce):
        selected = {}
        cursor = 0
        for i in range(steps):
            for _ in range(2):
                op, src = gene[cursor]
                cursor += 1
                selected[(i, int(src))] = op
            for j in range(i + 2):
                onehot = [0.0] * len(PRIMITIVES)
                onehot[PRIMITIVES.index(selected.get((i, j), "none"))] = 1.0
                vec.extend(onehot)
    return np.asarray(vec, dtype=np.float32)


def _rbf_kernel(a, b, length_scale):
    """RBF 核矩阵: exp(-||a-b||^2 / (2 * l^2))"""
    sq = (
        np.sum(a * a, axis=1)[:, None]
        + np.sum(b * b, axis=1)[None, :]
        - 2.0 * a @ b.T
    )
    return np.exp(-np.maximum(sq, 0.0) / (2.0 * length_scale ** 2))


class GaussianProcess:
    """小规模 GP 回归(RBF 核 + Cholesky 分解), 适用于 BO 中数百样本以内的代理拟合"""

    def __init__(self, noise=1e-2, length_scale=None):
        self.noise = float(noise)
        self.length_scale = length_scale
        self._X = None
        self._alpha = None
        self._L = None
        self._y_mean = 0.0
        self._y_std = 1.0

    def fit(self, X, y):
        X = np.asarray(X, dtype=np.float64)
        y = np.asarray(y, dtype=np.float64)
        self._y_mean = float(y.mean())
        self._y_std = float(y.std()) or 1.0
        yn = (y - self._y_mean) / self._y_std

        if self.length_scale is None:
            # 长度尺度取样本间距离中位数, 避免核过尖/过平
            dist = np.sqrt(np.maximum(
                np.sum(X * X, axis=1)[:, None] + np.sum(X * X, axis=1)[None, :] - 2.0 * X @ X.T,
                0.0,
            ))
            upper = dist[np.triu_indices(len(X), k=1)]
            self._l = float(np.median(upper)) if len(upper) else 1.0
            self._l = max(self._l, 1e-3)
        else:
            self._l = float(self.length_scale)

        K = _rbf_kernel(X, X, self._l) + self.noise * np.eye(len(X))
        self._L = np.linalg.cholesky(K + 1e-8 * np.eye(len(X)))
        self._alpha = np.linalg.solve(self._L.T, np.linalg.solve(self._L, yn))
        self._X = X
        return self

    def predict(self, X):
        """返回 (均值, 标准差), 已还原到原始 y 尺度"""
        X = np.asarray(X, dtype=np.float64)
        Ks = _rbf_kernel(X, self._X, self._l)
        mean = Ks @ self._alpha
        v = np.linalg.solve(self._L, Ks.T)
        var = np.diag(_rbf_kernel(X, X, self._l)) - np.sum(v * v, axis=0)
        std = np.sqrt(np.maximum(var, 1e-12))
        return mean * self._y_std + self._y_mean, std * self._y_std


def expected_improvement(mean, std, best_y, xi=0.01):
    """EI 采集函数: 平衡 exploitation(均值高) 与 exploration(方差大)"""
    mean = np.asarray(mean, dtype=np.float64)
    std = np.maximum(np.asarray(std, dtype=np.float64), 1e-9)
    imp = mean - float(best_y) - float(xi)
    z = torch.as_tensor(imp / std, dtype=torch.float64)
    cdf = (0.5 * (1.0 + torch.erf(z / math.sqrt(2.0)))).numpy()
    pdf = (torch.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi)).numpy()
    return imp * cdf + std * pdf


class _PredictorMLP(nn.Module):
    def __init__(self, in_dim, hidden=64):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(in_dim, hidden),
            nn.ReLU(),
            nn.Linear(hidden, hidden),
            nn.ReLU(),
            nn.Linear(hidden, 1),
        )

    def forward(self, x):
        return self.net(x).squeeze(-1)


class PredictorEnsemble:
    """
    MLP 集成预测器(BANANAS/NPENAS): 多个独立初始化的 MLP 拟合 架构编码 -> 验证精度,
    成员均值作为预测分数, 成员间标准差作为不确定性
    """

    def __init__(self, num_members=3, hidden=64, epochs=60, lr=1e-2, seed=0):
        self.num_members = max(int(num_members), 1)
        self.hidden = int(hidden)
        self.epochs = int(epochs)
        self.lr = float(lr)
        self.seed = int(seed)
        self._members = []
        self._y_mean = 0.0
        self._y_std = 1.0

    def fit(self, X, y):
        X = torch.as_tensor(np.asarray(X, dtype=np.float32))
        y = np.asarray(y, dtype=np.float64)
        self._y_mean = float(y.mean())
        self._y_std = float(y.std()) or 1.0
        yt = torch.as_tensor(((y - self._y_mean) / self._y_std).astype(np.float32))

        self._members = []
        for m in range(self.num_members):
            torch.manual_seed(self.seed + m)
            model = _PredictorMLP(X.shape[1], self.hidden)
            opt = torch.optim.Adam(model.parameters(), lr=self.lr)
            model.train()
            for _ in range(self.epochs):
                opt.zero_grad()
                loss = nn.functional.mse_loss(model(X), yt)
                loss.backward()
                opt.step()
            model.eval()
            self._members.append(model)
        return self

    def predict(self, X):
        """返回 (成员均值, 成员间标准差), 已还原到原始 y 尺度"""
        X = torch.as_tensor(np.asarray(X, dtype=np.float32))
        with torch.no_grad():
            preds = torch.stack([m(X) for m in self._members]).numpy()
        mean = preds.mean(axis=0) * self._y_std + self._y_mean
        std = preds.std(axis=0) * self._y_std
        return mean, std