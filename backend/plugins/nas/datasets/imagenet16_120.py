# -*- coding: utf-8 -*-
"""ImageNet16-120 (NAS-Bench-201): 16×16 下采样 ImageNet 子集"""
import hashlib
import os
import pickle
import sys

import numpy as np
import torch.utils.data as data
import torchvision.transforms as transforms
from PIL import Image

from .constants import IMAGENET16_MEAN, IMAGENET16_NUM_CLASSES, IMAGENET16_STD
from .registry import register_dataset
from .transforms import Cutout

IMAGENET16_DIRNAME = "ImageNet16"
IMAGENET16_DOWNLOAD_HINT = (
    "ImageNet16-120 需手动下载 NAS-Bench-201 训练数据包中的 ImageNet16 目录, "
    "解压后将 train_data_batch_* 与 val_data 放入 "
    f"{{root}}/{IMAGENET16_DIRNAME}/ (或直接在数据集 path 指向该目录)。"
    "下载: https://drive.google.com/open?id=1L0Lzq8rWpZLPfiQGd6QR8q5xLV88emU7"
)

TRAIN_FILES = (
    ("train_data_batch_1", "27846dcaa50de8e21a7d1a35f30f0e91"),
    ("train_data_batch_2", "c7254a054e0e795c69120a5727050e3f"),
    ("train_data_batch_3", "4333d3df2e5ffb114b05d2ffc19b1e87"),
    ("train_data_batch_4", "1620cdf193304f4a92677b695d70d10f"),
    ("train_data_batch_5", "348b3c2fdbb3940c4e9e834affd3b18d"),
    ("train_data_batch_6", "6e765307c242a1b3d7d5ef9139b48945"),
    ("train_data_batch_7", "564926d8cbf8fc4818ba23d2faac7564"),
    ("train_data_batch_8", "f4755871f718ccb653440b9dd0ebac66"),
    ("train_data_batch_9", "bb6dd660c38c58552125b1a92f86b5d4"),
    ("train_data_batch_10", "8f03f34ac4b42271a294f91bf480f29b"),
)
VAL_FILE = ("val_data", "3410e3017fdaefba8d5073aaa65e4bd6")


def _file_md5(path, chunk_size=1024 * 1024):
    digest = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _has_imagenet16_files(root):
    if not root or not os.path.isdir(root):
        return False
    train_ok = all(os.path.isfile(os.path.join(root, name)) for name, _ in TRAIN_FILES)
    val_ok = os.path.isfile(os.path.join(root, VAL_FILE[0]))
    return train_ok and val_ok


def _resolve_imagenet16_root(root):
    candidates = [root]
    if root:
        candidates.append(os.path.join(root, IMAGENET16_DIRNAME))
    for candidate in candidates:
        if _has_imagenet16_files(candidate):
            return candidate
    expected = os.path.join(root or "", IMAGENET16_DIRNAME)
    raise ValueError(f"{IMAGENET16_DOWNLOAD_HINT.format(root=root or expected)}")


def _ensure_imagenet16_ready(root):
    data_root = _resolve_imagenet16_root(root)
    for filename, checksum in TRAIN_FILES + (VAL_FILE,):
        fpath = os.path.join(data_root, filename)
        if _file_md5(fpath) != checksum:
            raise ValueError(
                f"ImageNet16 文件校验失败: {fpath}。"
                f"{IMAGENET16_DOWNLOAD_HINT.format(root=root)}"
            )
    return data_root


class ImageNet16Dataset(data.Dataset):
    """Downsampled ImageNet (16×16), 可选截取前 num_classes 类 (NAS-Bench-201 用 120 类)"""

    def __init__(self, root, train, transform, num_classes=IMAGENET16_NUM_CLASSES):
        self.root = root
        self.transform = transform
        self.train = train
        self.num_classes = num_classes
        if not _has_imagenet16_files(root):
            raise RuntimeError(f"ImageNet16 目录不完整: {root}")

        file_entries = TRAIN_FILES if train else (VAL_FILE,)
        images, targets = [], []
        for filename, _checksum in file_entries:
            with open(os.path.join(root, filename), "rb") as fh:
                if sys.version_info[0] == 2:
                    entry = pickle.load(fh)
                else:
                    entry = pickle.load(fh, encoding="latin1")
            images.append(entry["data"])
            targets.extend(entry["labels"])

        images = np.vstack(images).reshape(-1, 3, 16, 16).transpose((0, 2, 3, 1))
        if num_classes is not None:
            filtered_images, filtered_targets = [], []
            for image, label in zip(images, targets):
                if 1 <= label <= num_classes:
                    filtered_images.append(image)
                    filtered_targets.append(label)
            images = filtered_images
            targets = filtered_targets

        self.data = images
        self.targets = targets

    def __getitem__(self, index):
        image = Image.fromarray(self.data[index])
        target = self.targets[index] - 1
        if self.transform is not None:
            image = self.transform(image)
        return image, target

    def __len__(self):
        return len(self.data)


def _build_transforms(params, *, augment):
    cutout_len = int(params.get("cutout_length", 4))
    if augment:
        train_transform = transforms.Compose([
            transforms.RandomHorizontalFlip(),
            transforms.RandomCrop(16, padding=2),
            transforms.ToTensor(),
            transforms.Normalize(IMAGENET16_MEAN, IMAGENET16_STD),
        ])
        if params.get("cutout", True):
            train_transform.transforms.append(Cutout(cutout_len))
        return train_transform
    return transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(IMAGENET16_MEAN, IMAGENET16_STD),
    ])


def _build_imagenet16_120_search(root, params, dataset_meta=None):
    data_root = _ensure_imagenet16_ready(root)
    train_transform = _build_transforms(params, augment=True)
    valid_transform = _build_transforms(params, augment=False)
    train_data = ImageNet16Dataset(data_root, True, train_transform, IMAGENET16_NUM_CLASSES)
    valid_data = ImageNet16Dataset(data_root, True, valid_transform, IMAGENET16_NUM_CLASSES)
    if len(train_data) != 151700:
        raise ValueError(f"ImageNet16-120 训练集样本数异常: {len(train_data)}, 期望 151700")
    return train_data, valid_data, 3


def _build_imagenet16_120_eval(root, params, dataset_meta=None):
    data_root = _ensure_imagenet16_ready(root)
    train_transform = _build_transforms(params, augment=True)
    valid_transform = _build_transforms(params, augment=False)
    train_data = ImageNet16Dataset(data_root, True, train_transform, IMAGENET16_NUM_CLASSES)
    valid_data = ImageNet16Dataset(data_root, False, valid_transform, IMAGENET16_NUM_CLASSES)
    if len(train_data) != 151700 or len(valid_data) != 6000:
        raise ValueError(
            f"ImageNet16-120 样本数异常: train={len(train_data)} test={len(valid_data)}, "
            "期望 151700 / 6000"
        )
    return train_data, valid_data, 3


def register_imagenet16_120_dataset():
    register_dataset("imagenet16_120", _build_imagenet16_120_search, _build_imagenet16_120_eval)
