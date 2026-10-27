# -*- coding: utf-8 -*-
"""预置 STL-10 / ImageNet16-120 数据集记录 (NAS-Bench-201 Phase 1)"""
from django.db import migrations

BUILTIN_DATASETS = (
    {
        "name": "STL-10",
        "code": "stl10",
        "task_type": "classification",
        "path": "",
        "num_classes": 10,
        "image_size": 96,
        "status": True,
        "description": "10 类自然图像, 96×96 RGB。路径留空时首次训练自动下载。",
    },
    {
        "name": "ImageNet16-120",
        "code": "imagenet16_120",
        "task_type": "classification",
        "path": "",
        "num_classes": 120,
        "image_size": 16,
        "status": True,
        "description": (
            "NAS-Bench-201 基准: 16×16 下采样 ImageNet 前 120 类。"
            "需从 NAS-Bench-201 训练数据包解压 ImageNet16 目录至 backend/data/imagenet16_120/ImageNet16/, "
            "或在 path 指向含 train_data_batch_* 与 val_data 的目录。"
            "下载: https://drive.google.com/open?id=1L0Lzq8rWpZLPfiQGd6QR8q5xLV88emU7"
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
        ("nas", "0032_celery_queue_label"),
    ]

    operations = [
        migrations.RunPython(_init_datasets, migrations.RunPython.noop),
    ]
