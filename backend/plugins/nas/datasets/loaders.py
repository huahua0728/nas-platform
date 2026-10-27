# -*- coding: utf-8 -*-
"""统一 DataLoader 构建(搜索期 train/valid 切分 vs 评估期 train/test)"""
import os

import numpy as np
import torch.utils.data

from application import settings as app_settings

from .imagefolder import resolve_imagefolder_builder
from .imagenet import is_imagenet_code
from .registry import EVAL_BUILDERS, SEARCH_BUILDERS, list_supported_datasets


def _dataset_root(dataset, code):
    from .imagefolder import _is_imagefolder_code

    if dataset and dataset.path:
        return dataset.path
    if _is_imagefolder_code(code) or is_imagenet_code(code):
        label = "ImageNet" if is_imagenet_code(code) else "ImageFolder"
        raise ValueError(f"{label} 数据集 [{code}] 必须在数据集管理中配置 path")
    root = os.path.join(app_settings.BASE_DIR, "data", code)
    os.makedirs(root, exist_ok=True)
    return root


def _loader_kwargs(params):
    num_workers = int(params.get("num_workers", 0) or 0)
    return {"pin_memory": False, "num_workers": max(num_workers, 0)}


def _dataset_meta(dataset):
    if not dataset:
        return {}
    return {
        "image_size": getattr(dataset, "image_size", None),
        "num_classes": getattr(dataset, "num_classes", None),
    }


def _invoke_builder(builder, root, params, dataset):
    meta = _dataset_meta(dataset)
    try:
        return builder(root, params, meta)
    except TypeError:
        return builder(root, params)


def get_search_loaders(dataset, params):
    """架构搜索: 训练集按 train_portion 切分为 train/valid(DARTS 标准做法)"""
    code = dataset.code if dataset else "cifar10"
    builder = resolve_imagefolder_builder(code, SEARCH_BUILDERS)
    if not builder:
        raise ValueError(f"数据集 [{code}] 暂不支持, 可选: {list_supported_datasets()}")

    root = _dataset_root(dataset, code)
    train_data, valid_data, in_channels = _invoke_builder(builder, root, params, dataset)

    num_train = len(train_data)
    indices = list(range(num_train))
    split = int(np.floor(params.get("train_portion", 0.5) * num_train))
    batch_size = params.get("batch_size", 96)
    loader_kw = _loader_kwargs(params)

    train_queue = torch.utils.data.DataLoader(
        train_data, batch_size=batch_size,
        sampler=torch.utils.data.sampler.SubsetRandomSampler(indices[:split]),
        **loader_kw,
    )
    valid_queue = torch.utils.data.DataLoader(
        valid_data, batch_size=batch_size,
        sampler=torch.utils.data.sampler.SubsetRandomSampler(indices[split:]),
        **loader_kw,
    )
    return train_queue, valid_queue, in_channels


def get_eval_loaders(dataset, params):
    """重训评估: 全量训练集 + 测试集"""
    code = dataset.code if dataset else "cifar10"
    builder = resolve_imagefolder_builder(code, EVAL_BUILDERS)
    if not builder:
        raise ValueError(f"数据集 [{code}] 暂不支持, 可选: {list_supported_datasets()}")

    root = _dataset_root(dataset, code)
    train_data, valid_data, in_channels = _invoke_builder(builder, root, params, dataset)
    batch_size = params.get("batch_size", 96)
    loader_kw = _loader_kwargs(params)

    train_queue = torch.utils.data.DataLoader(
        train_data, batch_size=batch_size, shuffle=True, **loader_kw,
    )
    valid_queue = torch.utils.data.DataLoader(
        valid_data, batch_size=batch_size, shuffle=False, **loader_kw,
    )
    return train_queue, valid_queue, in_channels
