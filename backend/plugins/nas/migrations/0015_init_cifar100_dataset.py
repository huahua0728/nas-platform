# -*- coding: utf-8 -*-
"""预置 CIFAR-100 数据集记录"""
from django.db import migrations

CIFAR100_RECORD = {
    "name": "CIFAR-100",
    "code": "cifar100",
    "task_type": "classification",
    "path": "",
    "num_classes": 100,
    "image_size": 32,
    "status": True,
    "description": "100类自然图像, 32×32。路径留空时首次训练自动下载。",
}


def _init_cifar100(apps, schema_editor):
    NasDataset = apps.get_model("nas", "NasDataset")
    if not NasDataset.objects.filter(code="cifar100").exists():
        NasDataset.objects.create(**CIFAR100_RECORD)


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0014_fix_rsps_category"),
    ]

    operations = [
        migrations.RunPython(_init_cifar100, migrations.RunPython.noop),
    ]
