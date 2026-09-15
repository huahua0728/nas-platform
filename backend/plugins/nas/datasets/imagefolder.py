# -*- coding: utf-8 -*-
"""
ImageFolder 自定义分类数据集
目录结构:
  {path}/train/<class_name>/*.jpg   # 搜索期从此切分 train/valid
  {path}/test/<class_name>/*.jpg    # 重训评估期作为测试集(若无 test/ 则用 val/)
"""
import os

import torchvision.datasets as dset
import torchvision.transforms as transforms

from .constants import CIFAR_MEAN, CIFAR_STD
from .registry import register_dataset


def _is_imagefolder_code(code):
    code = (code or "").strip()
    return code == "imagefolder" or code.startswith("imagefolder_")


def _resolve_eval_split(root):
    for name in ("test", "val", "valid"):
        candidate = os.path.join(root, name)
        if os.path.isdir(candidate):
            return candidate
    return None


def _build_transforms(image_size, augment=True):
    if augment:
        train_transform = transforms.Compose([
            transforms.Resize((image_size, image_size)),
            transforms.RandomHorizontalFlip(),
            transforms.ToTensor(),
            transforms.Normalize(CIFAR_MEAN, CIFAR_STD),
        ])
    else:
        train_transform = transforms.Compose([
            transforms.Resize((image_size, image_size)),
            transforms.ToTensor(),
            transforms.Normalize(CIFAR_MEAN, CIFAR_STD),
        ])
    valid_transform = transforms.Compose([
        transforms.Resize((image_size, image_size)),
        transforms.ToTensor(),
        transforms.Normalize(CIFAR_MEAN, CIFAR_STD),
    ])
    return train_transform, valid_transform


def _build_imagefolder_search(root, params, dataset_meta=None):
    meta = dataset_meta or {}
    image_size = int(meta.get("image_size") or params.get("image_size") or 32)
    train_dir = os.path.join(root, "train")
    if not os.path.isdir(train_dir):
        raise ValueError(f"ImageFolder 缺少 train/ 目录: {train_dir}")

    train_transform, valid_transform = _build_transforms(image_size, augment=True)
    train_data = dset.ImageFolder(root=train_dir, transform=train_transform)
    valid_data = dset.ImageFolder(root=train_dir, transform=valid_transform)
    sample, _, _ = train_data[0]
    in_channels = sample.shape[0]
    return train_data, valid_data, in_channels


def _build_imagefolder_eval(root, params, dataset_meta=None):
    meta = dataset_meta or {}
    image_size = int(meta.get("image_size") or params.get("image_size") or 32)
    train_dir = os.path.join(root, "train")
    test_dir = _resolve_eval_split(root)
    if not os.path.isdir(train_dir):
        raise ValueError(f"ImageFolder 缺少 train/ 目录: {train_dir}")
    if not test_dir:
        raise ValueError(f"ImageFolder 缺少 test/ 或 val/ 目录: {root}")

    train_transform, valid_transform = _build_transforms(image_size, augment=True)
    train_data = dset.ImageFolder(root=train_dir, transform=train_transform)
    valid_data = dset.ImageFolder(root=test_dir, transform=valid_transform)
    sample, _, _ = train_data[0]
    in_channels = sample.shape[0]
    return train_data, valid_data, in_channels


def register_imagefolder_dataset():
    register_dataset("imagefolder", _build_imagefolder_search, _build_imagefolder_eval)


def resolve_imagefolder_builder(code, builders):
    """imagefolder / imagefolder_* 均走 ImageFolder builder"""
    if _is_imagefolder_code(code):
        return builders.get("imagefolder")
    return builders.get(code)
