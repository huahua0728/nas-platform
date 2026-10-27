# -*- coding: utf-8 -*-
"""预置 ImageNet-1k / ImageNet-100 数据集记录 (Phase 2)"""
from django.db import migrations

BUILTIN_DATASETS = (
    {
        "name": "ImageNet-1k",
        "code": "imagenet1k",
        "task_type": "classification",
        "path": "",
        "num_classes": 1000,
        "image_size": 224,
        "status": True,
        "description": (
            "ILSVRC2012 完整 1000 类, 224×224。"
            "path 必填, 目录结构: train/<synset>/ 与 val/<synset>/。"
            "不支持自动下载, 请从 ImageNet 官网获取后挂载本地路径。"
        ),
    },
    {
        "name": "ImageNet-100",
        "code": "imagenet100",
        "task_type": "classification",
        "path": "",
        "num_classes": 100,
        "image_size": 224,
        "status": True,
        "description": (
            "ImageNet-1k 的 100 类轻量子集 (按 synset 名称排序取前 100 类), 224×224。"
            "path 必填, 目录结构与 ImageNet-1k 相同 (train/ + val/)。"
            "适合算力有限时的最终评估对齐实验。"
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
        ("nas", "0033_init_stl10_imagenet16_120"),
    ]

    operations = [
        migrations.RunPython(_init_datasets, migrations.RunPython.noop),
    ]
