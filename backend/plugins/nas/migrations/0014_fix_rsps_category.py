# -*- coding: utf-8 -*-
"""修正 RSPS 算法类别: random -> one_shot (与模型/前端枚举一致)"""
from django.db import migrations


def _fix_rsps_category(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    NasAlgorithm.objects.filter(code="rsps", category="random").update(category="one_shot")


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0013_init_rsps_algorithm"),
    ]

    operations = [
        migrations.RunPython(_fix_rsps_category, migrations.RunPython.noop),
    ]
