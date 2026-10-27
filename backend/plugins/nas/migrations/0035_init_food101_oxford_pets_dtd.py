# -*- coding: utf-8 -*-
"""预置 Food-101 / Oxford-IIIT Pets / DTD 数据集记录 (Phase 3 迁移评估)"""
from django.db import migrations

BUILTIN_DATASETS = (
    {
        "name": "Food-101",
        "code": "food101",
        "task_type": "classification",
        "path": "",
        "num_classes": 101,
        "image_size": 224,
        "status": True,
        "description": "101 类食物图像, 224×224。路径留空时首次训练自动下载(约 5GB)。常用于架构迁移评估。",
    },
    {
        "name": "Oxford-IIIT Pets",
        "code": "oxford_pets",
        "task_type": "classification",
        "path": "",
        "num_classes": 37,
        "image_size": 224,
        "status": True,
        "description": "37 类宠物品种, 224×224。路径留空时首次训练自动下载。常用于细粒度迁移评估。",
    },
    {
        "name": "DTD",
        "code": "dtd",
        "task_type": "classification",
        "path": "",
        "num_classes": 47,
        "image_size": 224,
        "status": True,
        "description": "47 类可描述纹理 (Describable Textures), 224×224。路径留空时首次训练自动下载。常用于域偏移/纹理迁移评估。",
    },
)


def _init_datasets(apps, schema_editor):
    NasDataset = apps.get_model("nas", "NasDataset")
    for rec in BUILTIN_DATASETS:
        if not NasDataset.objects.filter(code=rec["code"]).exists():
            NasDataset.objects.create(**rec)


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0034_init_imagenet1k_imagenet100"),
    ]

    operations = [
        migrations.RunPython(_init_datasets, migrations.RunPython.noop),
    ]
