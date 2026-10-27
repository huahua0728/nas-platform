# -*- coding: utf-8 -*-
"""预置 Phase 4 + 扩展 benchmark 数据集记录"""
from django.db import migrations

BUILTIN_DATASETS = (
    {
        "name": "Stanford Cars",
        "code": "stanford_cars",
        "task_type": "classification",
        "path": "",
        "num_classes": 196,
        "image_size": 224,
        "status": True,
        "description": (
            "196 类细粒度汽车分类, 224×224。"
            "路径留空时尝试自动下载; 若官方源失效, 请手动放置 stanford_cars/ 目录至 backend/data/stanford_cars/ "
            "或配置 path(Kaggle/torchvision 兼容格式)。"
        ),
    },
    {
        "name": "FGVC Aircraft",
        "code": "fgvc_aircraft",
        "task_type": "classification",
        "path": "",
        "num_classes": 100,
        "image_size": 224,
        "status": True,
        "description": "100 类飞机型号(variant 级), 224×224。路径留空时首次训练自动下载。常用于细粒度迁移评估。",
    },
    {
        "name": "Places365-Standard",
        "code": "places365",
        "task_type": "classification",
        "path": "",
        "num_classes": 365,
        "image_size": 256,
        "status": True,
        "description": (
            "365 类场景分类(Places365-Standard), 256×256 轻量版。"
            "路径留空时首次训练自动下载(体积较大, 约 24GB+)。建议 GPU 与充足磁盘。"
        ),
    },
    {
        "name": "EMNIST (balanced)",
        "code": "emnist",
        "task_type": "classification",
        "path": "",
        "num_classes": 47,
        "image_size": 28,
        "status": True,
        "description": "Extended MNIST balanced 子集, 47 类, 28×28 单通道。路径留空自动下载。",
    },
    {
        "name": "KMNIST",
        "code": "kmnist",
        "task_type": "classification",
        "path": "",
        "num_classes": 10,
        "image_size": 28,
        "status": True,
        "description": "日文假名分类, 10 类, 28×28 单通道。路径留空自动下载。MNIST 变体 benchmark。",
    },
    {
        "name": "ImageNet-10",
        "code": "imagenet10",
        "task_type": "classification",
        "path": "",
        "num_classes": 10,
        "image_size": 224,
        "status": True,
        "description": (
            "ImageNet-1k 的 10 类轻量子集(按 synset 排序取前 10 类), 224×224。"
            "path 必填, 目录结构与 ImageNet-1k 相同(train/ + val/)。"
        ),
    },
)


def _init_datasets(apps, schema_editor):
    NasDataset = apps.get_model("nas", "NasDataset")
    for rec in BUILTIN_DATASETS:
        if not NasDataset.objects.filter(code=rec["code"]).exists():
            NasDataset.objects.create(**rec)


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0036_update_mnist_dataset_description"),
    ]

    operations = [
        migrations.RunPython(_init_datasets, migrations.RunPython.noop),
    ]
