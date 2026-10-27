# -*- coding: utf-8 -*-
"""Tiny ImageNet-200 (64×64): 自动下载并按类整理验证集"""
import os
import shutil
import zipfile
from urllib.request import urlretrieve

import torchvision.datasets as dset
import torchvision.transforms as transforms

from .constants import TINY_IMAGENET_MEAN, TINY_IMAGENET_STD
from .registry import register_dataset
from .transforms import Cutout

TINY_IMAGENET_URL = "http://cs231n.stanford.edu/tiny-imagenet-200.zip"
TINY_IMAGENET_DIRNAME = "tiny-imagenet-200"
VAL_SORTED_DIRNAME = "val_sorted"
VAL_SORTED_MARKER = ".ready"


def _download_with_progress(url, dest):
    def _report(block_num, block_size, total_size):
        if total_size <= 0:
            return
        done = block_num * block_size
        pct = min(100, int(done * 100 / total_size))
        if block_num % 500 == 0 or done >= total_size:
            print(f"\r[Tiny ImageNet] 下载中 {pct}%", end="", flush=True)

    urlretrieve(url, dest, reporthook=_report)
    print()


def _ensure_tiny_imagenet_ready(root):
    """下载 zip 并解压; 将 val/images 按 val_annotations.txt 整理为 val_sorted/<类>/"""
    data_root = os.path.join(root, TINY_IMAGENET_DIRNAME)
    train_dir = os.path.join(data_root, "train")
    val_sorted = os.path.join(data_root, VAL_SORTED_DIRNAME)
    marker = os.path.join(val_sorted, VAL_SORTED_MARKER)

    if os.path.isfile(marker) and os.path.isdir(train_dir):
        return data_root, train_dir, val_sorted

    os.makedirs(root, exist_ok=True)
    zip_path = os.path.join(root, f"{TINY_IMAGENET_DIRNAME}.zip")
    if not os.path.isdir(train_dir):
        if not os.path.isfile(zip_path):
            print(f"[Tiny ImageNet] 开始下载: {TINY_IMAGENET_URL}")
            _download_with_progress(TINY_IMAGENET_URL, zip_path)
        print(f"[Tiny ImageNet] 解压至 {root}")
        with zipfile.ZipFile(zip_path, "r") as zf:
            zf.extractall(root)

    val_dir = os.path.join(data_root, "val")
    annotations = os.path.join(val_dir, "val_annotations.txt")
    val_images = os.path.join(val_dir, "images")
    if not os.path.isfile(annotations):
        raise ValueError(f"Tiny ImageNet 缺少验证集标注: {annotations}")

    if not os.path.isfile(marker):
        os.makedirs(val_sorted, exist_ok=True)
        with open(annotations, encoding="utf-8") as fh:
            for line in fh:
                parts = line.strip().split("\t")
                if len(parts) < 2:
                    continue
                filename, synset = parts[0], parts[1]
                src = os.path.join(val_images, filename)
                if not os.path.isfile(src):
                    continue
                class_dir = os.path.join(val_sorted, synset)
                os.makedirs(class_dir, exist_ok=True)
                dest = os.path.join(class_dir, filename)
                if not os.path.exists(dest):
                    try:
                        os.link(src, dest)
                    except OSError:
                        shutil.copy2(src, dest)
        with open(marker, "w", encoding="utf-8") as fh:
            fh.write("ok\n")

    return data_root, train_dir, val_sorted


def _class_imagefolder(root, transform):
    """train/<synset>/images/*.JPEG -> 展平为 ImageFolder 可识别的 <synset>/ 结构"""
    if not os.path.isdir(root):
        raise ValueError(f"Tiny ImageNet 目录不存在: {root}")

    flat_root = os.path.join(root, "_flat")
    marker = os.path.join(flat_root, ".ready")
    if os.path.isfile(marker):
        return dset.ImageFolder(root=flat_root, transform=transform)

    os.makedirs(flat_root, exist_ok=True)
    for synset in sorted(os.listdir(root)):
        synset_path = os.path.join(root, synset)
        images_dir = os.path.join(synset_path, "images")
        if not os.path.isdir(images_dir):
            continue
        class_dir = os.path.join(flat_root, synset)
        os.makedirs(class_dir, exist_ok=True)
        for name in os.listdir(images_dir):
            src = os.path.join(images_dir, name)
            if not os.path.isfile(src):
                continue
            dest = os.path.join(class_dir, name)
            if not os.path.exists(dest):
                try:
                    os.link(src, dest)
                except OSError:
                    shutil.copy2(src, dest)
    with open(marker, "w", encoding="utf-8") as fh:
        fh.write("ok\n")
    return dset.ImageFolder(root=flat_root, transform=transform)


def _build_tiny_imagenet_search(root, params, dataset_meta=None):
    _, train_dir, _ = _ensure_tiny_imagenet_ready(root)
    cutout_len = int(params.get("cutout_length", 8))
    train_transform = transforms.Compose([
        transforms.RandomCrop(64, padding=8),
        transforms.RandomHorizontalFlip(),
        transforms.ToTensor(),
        transforms.Normalize(TINY_IMAGENET_MEAN, TINY_IMAGENET_STD),
    ])
    if params.get("cutout", True):
        train_transform.transforms.append(Cutout(cutout_len))
    valid_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(TINY_IMAGENET_MEAN, TINY_IMAGENET_STD),
    ])
    train_data = _class_imagefolder(train_dir, train_transform)
    valid_data = _class_imagefolder(train_dir, valid_transform)
    return train_data, valid_data, 3


def _build_tiny_imagenet_eval(root, params, dataset_meta=None):
    _, train_dir, val_sorted = _ensure_tiny_imagenet_ready(root)
    cutout_len = int(params.get("cutout_length", 8))
    train_transform = transforms.Compose([
        transforms.RandomCrop(64, padding=8),
        transforms.RandomHorizontalFlip(),
        transforms.ToTensor(),
        transforms.Normalize(TINY_IMAGENET_MEAN, TINY_IMAGENET_STD),
    ])
    if params.get("cutout", True):
        train_transform.transforms.append(Cutout(cutout_len))
    valid_transform = transforms.Compose([
        transforms.ToTensor(),
        transforms.Normalize(TINY_IMAGENET_MEAN, TINY_IMAGENET_STD),
    ])
    train_data = _class_imagefolder(train_dir, train_transform)
    valid_data = dset.ImageFolder(root=val_sorted, transform=valid_transform)
    return train_data, valid_data, 3


def register_tiny_imagenet_dataset():
    register_dataset("tiny_imagenet", _build_tiny_imagenet_search, _build_tiny_imagenet_eval)
