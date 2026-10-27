# -*- coding: utf-8 -*-
"""ImageNet-1k / ImageNet-100: ILSVRC2012 标准目录结构 (train/ + val/)"""
import os

import torchvision.datasets as dset
import torchvision.transforms as transforms

from .constants import IMAGENET1K_MEAN, IMAGENET1K_STD
from .registry import register_dataset

IMAGENET_CODES = frozenset({"imagenet1k", "imagenet100", "imagenet10"})


def is_imagenet_code(code):
    return (code or "").strip() in IMAGENET_CODES


def _resolve_val_dir(root):
    for name in ("val", "valid", "test"):
        candidate = os.path.join(root, name)
        if os.path.isdir(candidate):
            return candidate
    return None


def _require_imagenet_layout(root):
    root = (root or "").strip()
    if not root:
        raise ValueError(
            "ImageNet 数据集必须配置 path, 目录需含 train/ 与 val/(或 test/) 子目录, "
            "例如 /data/imagenet"
        )
    if not os.path.isdir(root):
        raise ValueError(f"ImageNet 路径不存在: {root}")
    train_dir = os.path.join(root, "train")
    val_dir = _resolve_val_dir(root)
    if not os.path.isdir(train_dir):
        raise ValueError(f"ImageNet 缺少 train/ 目录: {train_dir}")
    if not val_dir:
        raise ValueError(f"ImageNet 缺少 val/ 或 test/ 目录: {root}")
    return train_dir, val_dir


def _build_transforms(image_size, *, augment):
    if augment:
        train_transform = transforms.Compose([
            transforms.RandomResizedCrop(image_size),
            transforms.RandomHorizontalFlip(),
            transforms.ToTensor(),
            transforms.Normalize(IMAGENET1K_MEAN, IMAGENET1K_STD),
        ])
    else:
        train_transform = transforms.Compose([
            transforms.Resize(int(image_size * 256 / 224)),
            transforms.CenterCrop(image_size),
            transforms.ToTensor(),
            transforms.Normalize(IMAGENET1K_MEAN, IMAGENET1K_STD),
        ])
    resize_size = int(image_size * 256 / 224)
    valid_transform = transforms.Compose([
        transforms.Resize(resize_size),
        transforms.CenterCrop(image_size),
        transforms.ToTensor(),
        transforms.Normalize(IMAGENET1K_MEAN, IMAGENET1K_STD),
    ])
    return train_transform, valid_transform


class _FilteredImageFolder(dset.ImageFolder):
    """按类别数截取 ImageFolder (ImageNet-100 取排序后的前 N 类)"""

    def __init__(self, root, transform=None, num_classes=None):
        super().__init__(root=root, transform=transform)
        if not num_classes or num_classes >= len(self.classes):
            return

        selected = sorted(self.classes)[:num_classes]
        selected_set = set(selected)
        class_to_idx = {name: idx for idx, name in enumerate(selected)}
        samples = []
        for path, target in self.samples:
            class_name = self.classes[target]
            if class_name in selected_set:
                samples.append((path, class_to_idx[class_name]))
        self.classes = selected
        self.class_to_idx = class_to_idx
        self.samples = samples
        self.targets = [target for _, target in samples]


def _resolve_num_classes(dataset_meta, default):
    raw = (dataset_meta or {}).get("num_classes")
    if raw in (None, ""):
        return default
    return int(raw)


def _build_imagenet_search(root, params, dataset_meta=None):
    train_dir, _ = _require_imagenet_layout(root)
    image_size = int((dataset_meta or {}).get("image_size") or params.get("image_size") or 224)
    num_classes = _resolve_num_classes(dataset_meta, 1000)
    train_transform, valid_transform = _build_transforms(image_size, augment=True)
    train_data = _FilteredImageFolder(train_dir, train_transform, num_classes=num_classes)
    valid_data = _FilteredImageFolder(train_dir, valid_transform, num_classes=num_classes)
    if not len(train_data):
        raise ValueError(f"ImageNet train/ 无有效样本: {train_dir}")
    sample, _ = train_data[0]
    return train_data, valid_data, sample.shape[0]


def _build_imagenet_eval(root, params, dataset_meta=None):
    train_dir, val_dir = _require_imagenet_layout(root)
    image_size = int((dataset_meta or {}).get("image_size") or params.get("image_size") or 224)
    num_classes = _resolve_num_classes(dataset_meta, 1000)
    train_transform, valid_transform = _build_transforms(image_size, augment=True)
    train_data = _FilteredImageFolder(train_dir, train_transform, num_classes=num_classes)
    valid_data = _FilteredImageFolder(val_dir, valid_transform, num_classes=num_classes)
    if not len(train_data) or not len(valid_data):
        raise ValueError(f"ImageNet 样本为空: train={len(train_data)} val={len(valid_data)}")
    sample, _ = train_data[0]
    return train_data, valid_data, sample.shape[0]


def register_imagenet_datasets():
    register_dataset("imagenet1k", _build_imagenet_search, _build_imagenet_eval)
    register_dataset("imagenet100", _build_imagenet_search, _build_imagenet_eval)
    register_dataset("imagenet10", _build_imagenet_search, _build_imagenet_eval)
