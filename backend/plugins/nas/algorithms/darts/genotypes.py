# -*- coding: utf-8 -*-
"""
DARTS 架构定义(适配自 quark0/darts genotypes.py)
Genotype: 搜索得到的最终架构, 由 normal/reduce 两类细胞的连接组成
"""
from collections import namedtuple

Genotype = namedtuple("Genotype", "normal normal_concat reduce reduce_concat")

# 候选算子集合: 搜索时每条边从中选一个
PRIMITIVES = [
    "none",
    "max_pool_3x3",
    "avg_pool_3x3",
    "skip_connect",
    "sep_conv_3x3",
    "sep_conv_5x5",
    "dil_conv_3x3",
    "dil_conv_5x5",
]

# 论文中 DARTS 搜索得到的两个代表性架构(供参考/对比)
DARTS_V1 = Genotype(
    normal=[
        ("sep_conv_3x3", 1),
        ("sep_conv_3x3", 0),
        ("skip_connect", 0),
        ("sep_conv_3x3", 1),
        ("skip_connect", 0),
        ("sep_conv_3x3", 1),
        ("sep_conv_3x3", 0),
        ("skip_connect", 2),
    ],
    normal_concat=[2, 3, 4, 5],
    reduce=[
        ("max_pool_3x3", 0),
        ("max_pool_3x3", 1),
        ("skip_connect", 2),
        ("max_pool_3x3", 0),
        ("max_pool_3x3", 0),
        ("skip_connect", 2),
        ("skip_connect", 2),
        ("avg_pool_3x3", 0),
    ],
    reduce_concat=[2, 3, 4, 5],
)

DARTS_V2 = Genotype(
    normal=[
        ("sep_conv_3x3", 0),
        ("sep_conv_3x3", 1),
        ("sep_conv_3x3", 0),
        ("sep_conv_3x3", 1),
        ("sep_conv_3x3", 1),
        ("skip_connect", 0),
        ("skip_connect", 0),
        ("dil_conv_3x3", 2),
    ],
    normal_concat=[2, 3, 4, 5],
    reduce=[
        ("max_pool_3x3", 0),
        ("max_pool_3x3", 1),
        ("skip_connect", 2),
        ("max_pool_3x3", 1),
        ("max_pool_3x3", 0),
        ("skip_connect", 2),
        ("skip_connect", 2),
        ("max_pool_3x3", 1),
    ],
    reduce_concat=[2, 3, 4, 5],
)

DARTS = DARTS_V2


def parse_alpha_matrix(weights, primitives=None, steps=4, none_op="none"):
    """
    DARTS 离散化: 每个中间节点保留 2 条最强入边, 每条边取除 none 外概率最大的算子
    weights: (边数, 算子数), 边数=2+3+...+(steps+1)
    """
    import numpy as np

    primitives = list(primitives or PRIMITIVES)
    none_idx = primitives.index(none_op) if none_op in primitives else -1
    matrix = np.asarray(weights, dtype=float)
    gene = []
    n = 2
    start = 0
    for i in range(steps):
        end = start + n
        block = matrix[start:end]

        def edge_score(src):
            scores = [block[src][k] for k in range(block.shape[1]) if k != none_idx]
            return max(scores) if scores else -1e9

        edges = sorted(range(i + 2), key=lambda src: -edge_score(src))[:2]
        for src in edges:
            best = None
            for k in range(block.shape[1]):
                if k == none_idx:
                    continue
                if best is None or block[src][k] > block[src][best]:
                    best = k
            gene.append((primitives[int(best)], int(src)))
        start = end
        n += 1
    return gene


def alphas_to_genotype(normal, reduce_, primitives=None, steps=4, multiplier=4):
    """由 softmax 后的 alpha 矩阵得到 Genotype(与 Network.genotype 一致)"""
    concat = range(2 + steps - multiplier, steps + 2)
    return Genotype(
        normal=parse_alpha_matrix(normal, primitives, steps),
        normal_concat=concat,
        reduce=parse_alpha_matrix(reduce_, primitives, steps),
        reduce_concat=concat,
    )


def genotype_to_dict(genotype):
    """把Genotype转成可JSON序列化的dict, 存入NasResult.genotype供前端展示"""
    return {
        "normal": [{"op": op, "from": idx} for op, idx in genotype.normal],
        "normal_concat": list(genotype.normal_concat),
        "reduce": [{"op": op, "from": idx} for op, idx in genotype.reduce],
        "reduce_concat": list(genotype.reduce_concat),
    }


def alphas_to_genotype_dict(normal, reduce_, primitives=None, steps=4, multiplier=4):
    """由 alpha 矩阵直接得到可 JSON 的离散架构"""
    return genotype_to_dict(alphas_to_genotype(normal, reduce_, primitives, steps, multiplier))


def dict_to_genotype(data):
    """genotype_to_dict的逆操作: 从NasResult.genotype还原Genotype, 供重训评估构建派生网络"""
    if not data:
        raise ValueError("genotype为空, 无法构建派生网络")
    return Genotype(
        normal=[(e["op"], int(e["from"])) for e in data["normal"]],
        normal_concat=list(data.get("normal_concat") or range(2, 6)),
        reduce=[(e["op"], int(e["from"])) for e in data["reduce"]],
        reduce_concat=list(data.get("reduce_concat") or range(2, 6)),
    )
