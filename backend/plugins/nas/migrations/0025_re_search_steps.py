# -*- coding: utf-8 -*-
"""RE 算法 capabilities: 进度/轮次按 num_cycles(进化轮数), 非 DARTS epochs"""
from django.db import migrations

from nas.algorithms.capabilities import RE_CAPABILITIES

NUM_CYCLES_HELPER = "对应任务详情「轮次/进度」"


def configure_re_capabilities(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    algo = NasAlgorithm.objects.filter(code="re").first()
    if not algo:
        return

    algo.capabilities = dict(RE_CAPABILITIES)

    params_schema = dict(algo.params_schema or {})
    if "num_cycles" in params_schema:
        item = dict(params_schema["num_cycles"])
        item["helper"] = NUM_CYCLES_HELPER
        params_schema["num_cycles"] = item
        algo.params_schema = params_schema

    algo.save(update_fields=["capabilities", "params_schema"])


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0024_fix_re_device_params"),
    ]

    operations = [
        migrations.RunPython(configure_re_capabilities, migrations.RunPython.noop),
    ]
