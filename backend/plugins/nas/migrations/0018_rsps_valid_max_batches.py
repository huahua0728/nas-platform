# -*- coding: utf-8 -*-
"""RSPS: 增加 valid_max_batches 参数(采样验证加速) + paper 预设采样数说明"""
from django.db import migrations

VALID_MAX_BATCHES_SCHEMA = {
    "valid_max_batches": {
        "label": "验证每步最大batch数",
        "type": "number",
        "min": 1,
        "placeholder": "留空=与训练 max_batches 相同; 可单独限制采样验证耗时",
        "helper": "仅限制预热 probe 与采样步在验证集上的 batch 数; 训练仍用 max_batches",
    },
}

PAPER_NUM_SAMPLES = 256


def _patch_rsps_valid_batches(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    algo = NasAlgorithm.objects.filter(code="rsps").first()
    if not algo:
        return
    schema = dict(algo.params_schema or {})
    changed = False
    for key, rule in VALID_MAX_BATCHES_SCHEMA.items():
        if key not in schema:
            schema[key] = rule
            changed = True
    defaults = dict(algo.default_params or {})
    if "valid_max_batches" not in defaults:
        defaults["valid_max_batches"] = None
        changed = True
    if changed:
        algo.params_schema = schema
        algo.default_params = defaults
        algo.save(update_fields=["params_schema", "default_params"])


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0017_rsps_capabilities_search_steps"),
    ]

    operations = [
        migrations.RunPython(_patch_rsps_valid_batches, migrations.RunPython.noop),
    ]
