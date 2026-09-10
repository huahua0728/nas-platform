# -*- coding: utf-8 -*-
"""训练辅助工具(适配自 quark0/darts utils.py)"""
import numpy as np
import torch


class AvgrageMeter(object):
    """均值/累计计数器"""

    def __init__(self):
        self.reset()

    def reset(self):
        self.avg = 0
        self.sum = 0
        self.cnt = 0

    def update(self, val, n=1):
        self.sum += val * n
        self.cnt += n
        self.avg = self.sum / self.cnt


def accuracy(output, target, topk=(1,)):
    """计算top-k准确率(百分比)"""
    maxk = max(topk)
    batch_size = target.size(0)

    _, pred = output.topk(maxk, 1, True, True)
    pred = pred.t()
    correct = pred.eq(target.view(1, -1).expand_as(pred))

    res = []
    for k in topk:
        correct_k = correct[:k].reshape(-1).float().sum(0)
        res.append(correct_k.mul_(100.0 / batch_size))
    return res


class Cutout(object):
    """Cutout数据增强: 随机遮挡图像中的一个方块, DARTS默认启用"""

    def __init__(self, length):
        self.length = length

    def __call__(self, img):
        h, w = img.size(1), img.size(2)
        mask = np.ones((h, w), np.float32)
        y = np.random.randint(h)
        x = np.random.randint(w)

        y1 = np.clip(y - self.length // 2, 0, h)
        y2 = np.clip(y + self.length // 2, 0, h)
        x1 = np.clip(x - self.length // 2, 0, w)
        x2 = np.clip(x + self.length // 2, 0, w)

        mask[y1:y2, x1:x2] = 0.0
        mask = torch.from_numpy(mask)
        mask = mask.expand_as(img)
        img *= mask
        return img


def count_parameters_m(model, exclude_prefixes=()):
    """
    统计模型参数量(单位: 百万M)
    exclude_prefixes: 排除的参数名前缀, 如 ("auxiliary_head",) 不计辅助分类头
    """
    total = 0
    for name, p in model.named_parameters():
        if exclude_prefixes and any(name == prefix or name.startswith(prefix + ".") for prefix in exclude_prefixes):
            continue
        total += p.numel()
    return total / 1e6


def count_flops_m(model, input_size):
    """
    统计一次前向的计算量(单位: MFLOPs)
    口径: Conv2d/Linear 的乘加计为 2 FLOPs; BN/激活/池化不计; 在 eval() 下统计(辅助头不参与)
    :param input_size: (C, H, W)
    """
    import torch.nn as nn

    flops = [0]

    def _conv_hook(module, _inp, out):
        n, c_out, h, w = out.shape
        kh, kw = module.kernel_size
        cin_per_group = module.in_channels // module.groups
        flops[0] += 2 * n * c_out * h * w * cin_per_group * kh * kw
        if module.bias is not None:
            flops[0] += n * c_out * h * w

    def _linear_hook(module, _inp, out):
        n = out.shape[0]
        flops[0] += 2 * n * module.in_features * module.out_features
        if module.bias is not None:
            flops[0] += n * module.out_features

    hooks = []
    for module in model.modules():
        if isinstance(module, nn.Conv2d):
            hooks.append(module.register_forward_hook(_conv_hook))
        elif isinstance(module, nn.Linear):
            hooks.append(module.register_forward_hook(_linear_hook))

    was_training = model.training
    model.eval()
    device = next(model.parameters()).device
    dummy = torch.zeros(1, *input_size, device=device)
    with torch.no_grad():
        model(dummy)
    for hook in hooks:
        hook.remove()
    if was_training:
        model.train()
    return flops[0] / 1e6
