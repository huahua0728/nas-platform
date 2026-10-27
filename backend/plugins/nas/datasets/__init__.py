# -*- coding: utf-8 -*-
"""
NAS 公共数据集层: 搜索期(训练/验证切分)与评估期(全训练+测试) DataLoader (内置集见 classification/transfer/tiny_imagenet/imagenet16_120/imagenet 等)
新算法应通过本模块加载数据, 而非在算法包内重复注册。
"""
from .classification import register_builtin_datasets
from .imagefolder import register_imagefolder_dataset
from .tiny_imagenet import register_tiny_imagenet_dataset
from .imagenet16_120 import register_imagenet16_120_dataset
from .imagenet import register_imagenet_datasets
from .transfer import register_transfer_datasets
from .loaders import get_eval_loaders, get_search_loaders, list_supported_datasets
from .constants import CIFAR_MEAN, CIFAR_STD, MNIST_MEAN, MNIST_STD

register_builtin_datasets()
register_tiny_imagenet_dataset()
register_imagenet16_120_dataset()
register_imagenet_datasets()
register_transfer_datasets()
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
