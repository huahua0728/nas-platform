# -*- coding: utf-8 -*-
"""
预置 DARTS 可识别的数据集记录(cifar10 / mnist)
路径留空: 训练时代码按 code 自动下载到 backend/data/<code>
已存在同 code 记录则跳过, 不覆盖用户修改
"""
from django.db import migrations

BUILTIN_DATASETS = (
    {
        "name": "CIFAR-10",
        "code": "cifar10",
        "task_type": "classification",
        "path": "",
        "num_classes": 10,
        "image_size": 32,
        "status": True,
        "description": "10类自然图像, 32×32。路径留空时首次训练自动下载。",
    },
    {
        "name": "MNIST",
        "code": "mnist",
        "task_type": "classification",
        "path": "",
        "num_classes": 10,
        "image_size": 28,
        "status": True,
        "description": "10类手写数字, 28×28。路径留空时首次训练自动下载。",
    },
)


def _init_datasets(apps, schema_editor):
    NasDataset = apps.get_model("nas", "NasDataset")
    for rec in BUILTIN_DATASETS:
        if not NasDataset.objects.filter(code=rec["code"]).exists():
            NasDataset.objects.create(**rec)


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0006_retrain_evaluation"),
    ]

    operations = [
        migrations.RunPython(_init_datasets, migrations.RunPython.noop),
    ]
