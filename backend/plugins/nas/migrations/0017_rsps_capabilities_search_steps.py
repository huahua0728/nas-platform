# -*- coding: utf-8 -*-
"""RSPS capabilities: search_steps + sample_metrics(与 capabilities.py 模板对齐)"""
from django.db import migrations

RSPS_CAPS_PATCH = {
    "search_steps": "warmup_plus_samples",
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
}


def _patch_rsps_capabilities(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    algo = NasAlgorithm.objects.filter(code="rsps").first()
    if not algo:
        return
    caps = dict(algo.capabilities or {})
    changed = False
    if caps.get("search_steps") != RSPS_CAPS_PATCH["search_steps"]:
        caps["search_steps"] = RSPS_CAPS_PATCH["search_steps"]
        changed = True
    features = list(caps.get("features") or [])
    for feat in RSPS_CAPS_PATCH["features"]:
        if feat not in features:
            features.append(feat)
            changed = True
    if changed:
        caps["features"] = features
        caps.setdefault("phases", ["search", "retrain"])
        caps.setdefault("presets", ["quick", "demo", "paper"])
        caps.setdefault("result_type", "genotype")
        algo.capabilities = caps
        algo.save(update_fields=["capabilities"])


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0016_rsps_params_helpers"),
    ]

    operations = [
        migrations.RunPython(_patch_rsps_capabilities, migrations.RunPython.noop),
    ]
