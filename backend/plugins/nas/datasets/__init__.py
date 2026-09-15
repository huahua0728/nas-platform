# -*- coding: utf-8 -*-
"""
NAS 公共数据集层: 搜索期(训练/验证切分)与评估期(全训练+测试) DataLoader (cifar10/cifar100/mnist)
新算法应通过本模块加载数据, 而非在算法包内重复注册。
"""
from .classification import register_builtin_datasets
from .imagefolder import register_imagefolder_dataset
from .loaders import get_eval_loaders, get_search_loaders, list_supported_datasets
from .constants import CIFAR_MEAN, CIFAR_STD, MNIST_MEAN, MNIST_STD

register_builtin_datasets()
register_imagefolder_dataset()

__all__ = [
    "CIFAR_MEAN",
    "CIFAR_STD",
    "MNIST_MEAN",
    "MNIST_STD",
    "get_search_loaders",
    "get_eval_loaders",
    "list_supported_datasets",
]
