# -*- coding: utf-8 -*-
"""RSPS 参数说明: 明确总步数 = 预热轮次 + 采样数(替代 DARTS 的 epochs)"""
from django.db import migrations

RSPS_PARAMS_SCHEMA_PATCH = {
    "warmup_epochs": {
        "label": "超网预热轮次",
        "type": "number",
        "default": 2,
        "min": 1,
        "helper": "预热阶段训练共享权重; 与「随机采样架构数」相加即为任务总步数(进度条)",
    },
    "num_samples": {
        "label": "随机采样架构数",
        "type": "number",
        "default": 8,
        "min": 1,
        "helper": "预热结束后随机评估的架构个数; 总步数 = 本项 + 超网预热轮次",
    },
}


def _patch_rsps_schema(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    algo = NasAlgorithm.objects.filter(code="rsps").first()
    if not algo:
        return
    schema = dict(algo.params_schema or {})
    changed = False
    for key, patch in RSPS_PARAMS_SCHEMA_PATCH.items():
        if key not in schema:
            schema[key] = patch
            changed = True
        else:
            merged = dict(schema[key])
            if patch.get("helper") and merged.get("helper") != patch["helper"]:
                merged["helper"] = patch["helper"]
                schema[key] = merged
                changed = True
    caps = dict(algo.capabilities or {})
    if not caps.get("presets"):
        caps.setdefault("phases", ["search", "retrain"])
        caps.setdefault("features", ["training_curves", "arch_viz", "presets"])
        caps["presets"] = ["quick", "demo", "paper"]
        caps.setdefault("result_type", "genotype")
        algo.capabilities = caps
        changed = True
    if changed:
        algo.params_schema = schema
        algo.save(update_fields=["params_schema", "capabilities"])


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0015_init_cifar100_dataset"),
    ]

    operations = [
        migrations.RunPython(_patch_rsps_schema, migrations.RunPython.noop),
    ]
