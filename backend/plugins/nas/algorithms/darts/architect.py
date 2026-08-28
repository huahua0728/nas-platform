# -*- coding: utf-8 -*-
"""
DARTS 架构优化器(适配自 quark0/darts architect.py)
负责架构参数alpha的更新:
- 一阶近似: 直接在验证集上对alpha求梯度
- 二阶近似(unrolled=True, 默认): 先对网络权重w做一步虚拟更新, 再计算alpha梯度(含隐式梯度项)
适配说明: 新版PyTorch的add_/sub_不再支持位置参数, 已改为alpha=关键字/张量运算
"""
import numpy as np
import torch


def _concat(xs):
    return torch.cat([x.view(-1) for x in xs])


def _fill_unused_grads(grads, params):
    """未参与计算图的参数(如极小层数时某类alpha不被使用)梯度为None, 补零保证后续拼接/差分正常"""
    return [g if g is not None else torch.zeros_like(p) for g, p in zip(grads, params)]


class Architect(object):
    def __init__(self, model, args, device):
        self.network_momentum = args.get("momentum", 0.9)
        self.network_weight_decay = args.get("weight_decay", 3e-4)
        self.model = model
        self.device = device
        self.optimizer = torch.optim.Adam(
            self.model.arch_parameters(),
            lr=args.get("arch_learning_rate", 3e-4),
            betas=(0.5, 0.999),
            weight_decay=args.get("arch_weight_decay", 1e-3),
        )

    def _compute_unrolled_model(self, input, target, eta, network_optimizer):
        """对网络权重w做一步SGD虚拟更新, 返回展开后的新模型"""
        loss = self.model._loss(input, target)
        theta = _concat(self.model.parameters()).data
        try:
            moment = _concat(
                network_optimizer.state[v]["momentum_buffer"] for v in self.model.parameters()
            ).mul_(self.network_momentum)
        except Exception:
            moment = torch.zeros_like(theta)
        # allow_unused: 极小层数时部分参数可能不在计算图中, 补零梯度避免报错
        grads = _fill_unused_grads(
            torch.autograd.grad(loss, self.model.parameters(), allow_unused=True),
            self.model.parameters(),
        )
        dtheta = _concat(grads).data + self.network_weight_decay * theta
        unrolled_model = self._construct_model_from_theta(theta - eta * (moment + dtheta))
        return unrolled_model

    def step(self, input_train, target_train, input_valid, target_valid, eta, network_optimizer, unrolled):
        self.optimizer.zero_grad()
        if unrolled:
            self._backward_step_unrolled(input_train, target_train, input_valid, target_valid, eta, network_optimizer)
        else:
            self._backward_step(input_valid, target_valid)
        self.optimizer.step()

    def _backward_step(self, input_valid, target_valid):
        loss = self.model._loss(input_valid, target_valid)
        loss.backward()

    def _backward_step_unrolled(self, input_train, target_train, input_valid, target_valid, eta, network_optimizer):
        unrolled_model = self._compute_unrolled_model(input_train, target_train, eta, network_optimizer)
        unrolled_loss = unrolled_model._loss(input_valid, target_valid)

        unrolled_loss.backward()
        arch_params = list(unrolled_model.arch_parameters())
        dalpha = _fill_unused_grads([v.grad for v in arch_params], arch_params)
        vector = _fill_unused_grads([v.grad for v in unrolled_model.parameters()], unrolled_model.parameters())
        implicit_grads = self._hessian_vector_product(vector, input_train, target_train)

        for g, ig in zip(dalpha, implicit_grads):
            g.data.sub_(ig.data, alpha=eta)

        for v, g in zip(self.model.arch_parameters(), dalpha):
            if v.grad is None:
                v.grad = g.data.clone()
            else:
                v.grad.data.copy_(g.data)

    def _construct_model_from_theta(self, theta):
        model_new = self.model.new()
        model_dict = self.model.state_dict()

        params, offset = {}, 0
        for k, v in self.model.named_parameters():
            v_length = np.prod(v.size())
            params[k] = theta[offset:offset + v_length].view(v.size())
            offset += v_length

        assert offset == len(theta)
        model_dict.update(params)
        model_new.load_state_dict(model_dict)
        return model_new.to(self.device)

    def _hessian_vector_product(self, vector, input, target, r=1e-2):
        """有限差分近似 Hessian-向量积: R 方向扰动权重后对alpha梯度做差分"""
        R = r / _concat(vector).norm()
        arch_params = list(self.model.arch_parameters())
        for p, v in zip(self.model.parameters(), vector):
            p.data.add_(v, alpha=R)
        loss = self.model._loss(input, target)
        grads_p = _fill_unused_grads(torch.autograd.grad(loss, arch_params, allow_unused=True), arch_params)

        for p, v in zip(self.model.parameters(), vector):
            p.data.sub_(v, alpha=2 * R)
        loss = self.model._loss(input, target)
        grads_n = _fill_unused_grads(torch.autograd.grad(loss, arch_params, allow_unused=True), arch_params)

        for p, v in zip(self.model.parameters(), vector):
            p.data.add_(v, alpha=R)

        return [(x - y).div_(2 * R) for x, y in zip(grads_p, grads_n)]
