# -*- coding: utf-8 -*-
"""预置 SVHN / Fashion-MNIST / Tiny ImageNet 数据集记录"""
from django.db import migrations

BUILTIN_DATASETS = (
    {
        "name": "SVHN",
        "code": "svhn",
        "task_type": "classification",
        "path": "",
        "num_classes": 10,
        "image_size": 32,
        "status": True,
        "description": "Street View House Numbers, 32×32 RGB 数字分类。路径留空时首次训练自动下载。",
    },
    {
        "name": "Fashion-MNIST",
        "code": "fashion_mnist",
        "task_type": "classification",
        "path": "",
        "num_classes": 10,
        "image_size": 28,
        "status": True,
        "description": "10 类服饰灰度图像, 28×28。路径留空时首次训练自动下载。",
    },
    {
        "name": "Tiny ImageNet",
        "code": "tiny_imagenet",
        "task_type": "classification",
        "path": "",
        "num_classes": 200,
        "image_size": 64,
        "status": True,
        "description": "200 类自然图像, 64×64。路径留空时首次训练自动下载(约 237MB)。",
    },
)


def _init_datasets(apps, schema_editor):
    NasDataset = apps.get_model("nas", "NasDataset")
    for rec in BUILTIN_DATASETS:
        if not NasDataset.objects.filter(code=rec["code"]).exists():
            NasDataset.objects.create(**rec)


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0029_algorithm_descriptions"),
    ]

    operations = [
        migrations.RunPython(_init_datasets, migrations.RunPython.noop),
    ]
