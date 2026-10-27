# -*- coding: utf-8 -*-
"""
DARTS Genotype 上的 RL 控制器 (LSTM 逐步采样, 供 ENAS / NASNet 使用)

每个 cell (normal / reduce) 含 steps 个中间节点; 每节点选 2 条入边及对应算子。
"""
import torch
import torch.nn as nn

from nas.algorithms.darts.genotypes import Genotype, PRIMITIVES

SEARCH_OPS = [p for p in PRIMITIVES if p != "none"]
NUM_OPS = len(SEARCH_OPS)


def _concat_indices(steps, multiplier):
    return list(range(2 + steps - multiplier, steps + 2))


class MicroController(nn.Module):
    """逐步采样 DARTS Genotype 的 LSTM 控制器"""

    def __init__(self, steps=4, multiplier=4, hidden_size=64, num_layers=1):
        super().__init__()
        self.steps = steps
        self.multiplier = multiplier
        self.hidden_size = hidden_size
        self.num_layers = num_layers
        self.decision_embed = nn.Embedding(NUM_OPS + 8, hidden_size)
        self.lstm = nn.LSTM(hidden_size, hidden_size, num_layers=num_layers)
        self.src_heads = nn.ModuleList()
        self.op_heads = nn.ModuleList()
        for step in range(steps):
            n_nodes = step + 2
            self.src_heads.append(nn.Linear(hidden_size, n_nodes))
            self.src_heads.append(nn.Linear(hidden_size, n_nodes))
            self.op_heads.append(nn.Linear(hidden_size, NUM_OPS))
            self.op_heads.append(nn.Linear(hidden_size, NUM_OPS))
        self._init_hidden = nn.Parameter(torch.zeros(num_layers, 1, hidden_size))
        self._init_cell = nn.Parameter(torch.zeros(num_layers, 1, hidden_size))

    def _initial_state(self, batch_size, device):
        h0 = self._init_hidden.expand(-1, batch_size, -1).contiguous()
        c0 = self._init_cell.expand(-1, batch_size, -1).contiguous()
        return h0, c0

    def _sample_cell(self, device):
        h, c = self._initial_state(1, device)
        gene = []
        log_prob = torch.zeros(1, device=device)
        head_idx = 0

        for step in range(self.steps):
            n_nodes = step + 2

            # 第一条边: 源节点 + 算子
            logits_src = self.src_heads[head_idx](h[-1])
            dist_src = torch.distributions.Categorical(logits=logits_src[:, :n_nodes])
            src1 = dist_src.sample()
            log_prob = log_prob + dist_src.log_prob(src1)

            inp = self.decision_embed(src1 + NUM_OPS)
            _, (h, c) = self.lstm(inp.unsqueeze(0), (h, c))

            logits_op = self.op_heads[head_idx](h[-1])
            dist_op = torch.distributions.Categorical(logits=logits_op)
            op1 = dist_op.sample()
            log_prob = log_prob + dist_op.log_prob(op1)
            gene.append((SEARCH_OPS[int(op1.item())], int(src1.item())))

            inp = self.decision_embed(op1)
            _, (h, c) = self.lstm(inp.unsqueeze(0), (h, c))
            head_idx += 1

            # 第二条边: 源节点 (排除 src1) + 算子
            logits_src2 = self.src_heads[head_idx](h[-1]).clone()
            logits_src2[0, int(src1.item())] = -1e9
            dist_src2 = torch.distributions.Categorical(logits=logits_src2[:, :n_nodes])
            src2 = dist_src2.sample()
            log_prob = log_prob + dist_src2.log_prob(src2)

            inp = self.decision_embed(src2 + NUM_OPS)
            _, (h, c) = self.lstm(inp.unsqueeze(0), (h, c))

            logits_op2 = self.op_heads[head_idx](h[-1])
            dist_op2 = torch.distributions.Categorical(logits=logits_op2)
            op2 = dist_op2.sample()
            log_prob = log_prob + dist_op2.log_prob(op2)
            gene.append((SEARCH_OPS[int(op2.item())], int(src2.item())))

            inp = self.decision_embed(op2)
            _, (h, c) = self.lstm(inp.unsqueeze(0), (h, c))
            head_idx += 1

        concat = _concat_indices(self.steps, self.multiplier)
        return gene, concat, log_prob.squeeze(0)

    def sample(self, device=None):
        """
        采样完整 Genotype (normal + reduce)
        :return: (Genotype, log_prob tensor scalar)
        """
        device = device or next(self.parameters()).device
        normal, normal_concat, log_p_n = self._sample_cell(device)
        reduce, reduce_concat, log_p_r = self._sample_cell(device)
        genotype = Genotype(
            normal=normal,
            normal_concat=normal_concat,
            reduce=reduce,
            reduce_concat=reduce_concat,
        )
        return genotype, log_p_n + log_p_r

    def policy_loss(self, log_prob, reward, baseline):
        """REINFORCE 策略梯度损失 (baseline 降方差)"""
        advantage = reward - baseline
        return -(log_prob * advantage)
