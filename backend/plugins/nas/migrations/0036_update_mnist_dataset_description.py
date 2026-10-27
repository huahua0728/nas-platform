# -*- coding: utf-8 -*-
"""补全 MNIST 数据集描述"""
from django.db import migrations

MNIST_DESCRIPTION = (
    "经典手写数字分类基准, 28×28 单通道灰度, 10 类 (0-9), "
    "训练 6 万 / 测试 1 万张。路径留空自动下载。"
    "常用于 DARTS/RSPS/SNAS/RE 等 NAS 算法的快速验证与 CPU 调试。"
)


def _patch_mnist_description(apps, schema_editor):
    NasDataset = apps.get_model("nas", "NasDataset")
    NasDataset.objects.filter(code="mnist").update(description=MNIST_DESCRIPTION)


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0035_init_food101_oxford_pets_dtd"),
    ]

    operations = [
        migrations.RunPython(_patch_mnist_description, migrations.RunPython.noop),
    ]
