# -*- coding: utf-8 -*-
"""GA 架构交叉与变异: 在 DARTS Genotype 搜索空间内操作"""
from nas.algorithms.darts.genotypes import PRIMITIVES, Genotype


def crossover_genotypes(parent_a, parent_b, rng):
    """
    单点交叉: 随机选 normal/reduce 中的一个 gene 做交换
    """
    def _crossover_gene(gene_a, gene_b):
        if not gene_a or len(gene_a) != len(gene_b):
            return list(gene_a)
        point = int(rng.integers(0, len(gene_a)))
        child = list(gene_a[:point]) + list(gene_b[point:])
        return child

    concat_a = list(parent_a.normal_concat) if parent_a.normal_concat else list(range(2, 6))
    concat_b = list(parent_b.normal_concat) if parent_b.normal_concat else list(range(2, 6))

    if rng.random() < 0.5:
        normal = _crossover_gene(parent_a.normal, parent_b.normal)
        reduce = list(parent_a.reduce)
        concat_r = list(parent_a.reduce_concat) if parent_a.reduce_concat else concat_a
    else:
        normal = list(parent_a.normal)
        reduce = _crossover_gene(parent_a.reduce, parent_b.reduce)
        concat_r = _crossover_gene(
            list(parent_a.reduce_concat) if parent_a.reduce_concat else concat_a,
            list(parent_b.reduce_concat) if parent_b.reduce_concat else concat_b,
        )

    return Genotype(
        normal=tuple(normal),
        normal_concat=concat_a,
        reduce=tuple(reduce),
        reduce_concat=concat_r,
    )


def mutate_genotype_ga(genotype, rng, steps=4, multiplier=4, mutation_prob=0.3):
    """
    GA 变异: 以 mutation_prob 概率对每条边独立做算子/来源突变
    """
    ops = [p for p in PRIMITIVES if p != "none"]
    concat = list(range(2 + steps - multiplier, steps + 2))

    def _mutate_gene(gene_list):
        gene = list(gene_list)
        step_i = 0
        edge_cursor = 0
        for i in range(steps):
            for e in range(2):
                if edge_cursor >= len(gene):
                    break
                if rng.random() < mutation_prob:
                    op, src = gene[edge_cursor]
                    if rng.random() < 0.5:
                        candidates = [o for o in ops if o != op] or ops
                        gene[edge_cursor] = (str(rng.choice(candidates)), int(src))
                    else:
                        n_nodes = 2 + i
                        candidates = [c for c in range(n_nodes) if c != int(src)]
                        if candidates:
                            gene[edge_cursor] = (op, int(rng.choice(candidates)))
                edge_cursor += 1
        return tuple(gene)

    return Genotype(
        normal=_mutate_gene(genotype.normal),
        normal_concat=list(genotype.normal_concat) if genotype.normal_concat else concat,
        reduce=_mutate_gene(genotype.reduce),
        reduce_concat=list(genotype.reduce_concat) if genotype.reduce_concat else concat,
    )


def tournament_select(population, tournament_size, rng):
    """锦标赛选择: 从种群中随机抽 tournament_size 个, 返回适应度最高的"""
    indices = rng.choice(len(population), size=min(tournament_size, len(population)), replace=False)
    best = None
    for idx in indices:
        if best is None or population[idx]["val_acc"] > best["val_acc"]:
            best = population[idx]
    return best
