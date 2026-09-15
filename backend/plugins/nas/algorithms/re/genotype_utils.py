# -*- coding: utf-8 -*-
"""RE 架构变异: 在 DARTS Genotype 搜索空间内对边做算子/连接突变"""
from nas.algorithms.darts.genotypes import PRIMITIVES, Genotype


def mutate_genotype(genotype, rng, steps=4, multiplier=4, op_mutate_prob=0.5):
    """
    对 Genotype 做一次随机变异(Regularized Evolution 常用突变算子):
    随机选 normal/reduce 中的一条边, 以 op_mutate_prob 概率改算子, 否则改来源节点。
    """
    ops = [p for p in PRIMITIVES if p != "none"]
    concat = list(range(2 + steps - multiplier, steps + 2))

    def _mutate_gene(gene_list):
        gene = list(gene_list)
        if not gene:
            return tuple(gene)

        edge_idx = int(rng.integers(0, len(gene)))
        op, src = gene[edge_idx]

        step_i = 0
        cursor = 0
        for i in range(steps):
            for _ in range(2):
                if cursor == edge_idx:
                    step_i = i
                    break
                cursor += 1
            if cursor == edge_idx:
                break

        if rng.random() < op_mutate_prob:
            candidates = [o for o in ops if o != op] or ops
            gene[edge_idx] = (str(rng.choice(candidates)), int(src))
        else:
            n_nodes = 2 + step_i
            candidates = [c for c in range(n_nodes) if c != int(src)]
            if candidates:
                gene[edge_idx] = (op, int(rng.choice(candidates)))

        return tuple(gene)

    return Genotype(
        normal=_mutate_gene(genotype.normal),
        normal_concat=list(genotype.normal_concat) if genotype.normal_concat else concat,
        reduce=_mutate_gene(genotype.reduce),
        reduce_concat=list(genotype.reduce_concat) if genotype.reduce_concat else concat,
    )
