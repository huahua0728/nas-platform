# -*- coding: utf-8 -*-
"""修复 ENAS/NASNet 算法类别: rl -> reinforcement (界面显示「强化学习」)"""
from django.db import migrations


def _fix_rl_category(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    NasAlgorithm.objects.filter(code__in=["enas", "nasnet"], category="rl").update(
        category="reinforcement",
    )
    # 兼容其它误填 rl 的记录
    NasAlgorithm.objects.filter(category="rl").update(category="reinforcement")


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0041_init_enas_nasnet_algorithms"),
    ]

    operations = [
        migrations.RunPython(_fix_rl_category, migrations.RunPython.noop),
    ]
