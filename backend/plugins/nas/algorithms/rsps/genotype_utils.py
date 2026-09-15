# -*- coding: utf-8 -*-
"""
RSPS 架构采样与超网离散化前向
与 DARTS 共用 Genotype / PRIMITIVES 定义, 在超网上用 one-hot 边权评估随机架构
"""
import torch

from nas.algorithms.darts.genotypes import PRIMITIVES, Genotype


def sample_random_genotype(steps=4, multiplier=4, rng=None, exclude_none=True):
    """在 DARTS 搜索空间内均匀随机采样一个合法 Genotype"""
    import numpy as np

    rng = rng or np.random.default_rng()
    ops = [p for p in PRIMITIVES if p != "none"] if exclude_none else list(PRIMITIVES)
    concat = list(range(2 + steps - multiplier, steps + 2))

    def _sample_gene():
        gene = []
        for i in range(steps):
            candidates = list(range(i + 2))
            chosen = rng.choice(candidates, size=2, replace=False)
            for src in sorted(chosen):
                op = str(rng.choice(ops))
                gene.append((op, int(src)))
        return gene

    return Genotype(
        normal=_sample_gene(),
        normal_concat=concat,
        reduce=_sample_gene(),
        reduce_concat=concat,
    )


def gene_to_weight_matrix(gene, steps=4, primitives=None, device=None):
    """
    将离散 gene 转为超网 Cell.forward 所需的 (k, num_ops) 权重矩阵
    被选中的边对应算子 one-hot=1, 其余边全零(不参与该节点求和)
    """
    primitives = list(primitives or PRIMITIVES)
    k = sum(2 + i for i in range(steps))
    num_ops = len(primitives)
    mat = torch.zeros(k, num_ops, device=device)
    offset = 0
    gene_idx = 0
    for i in range(steps):
        n_nodes = 2 + i
        selected = {}
        for _ in range(2):
            op, from_idx = gene[gene_idx]
            gene_idx += 1
            selected[int(from_idx)] = op
        for j in range(n_nodes):
            if j in selected:
                op_idx = primitives.index(selected[j])
                mat[offset + j, op_idx] = 1.0
        offset += n_nodes
    if gene_idx != len(gene):
        raise ValueError(f"gene 长度与 steps 不匹配: {len(gene)} vs steps={steps}")
    return mat


def forward_with_genotype(model, input_tensor, genotype):
    """在 DARTS 超网上按固定 Genotype 做离散前向(参数共享评估)"""
    device = input_tensor.device
    normal_w = gene_to_weight_matrix(
        genotype.normal, steps=model._steps, device=device,
    )
    reduce_w = gene_to_weight_matrix(
        genotype.reduce, steps=model._steps, device=device,
    )
    s0 = s1 = model.stem(input_tensor)
    for cell in model.cells:
        weights = reduce_w if cell.reduction else normal_w
        s0, s1 = s1, cell(s0, s1, weights)
    out = model.global_pooling(s1)
    return model.classifier(out.view(out.size(0), -1))
