# -*- coding: utf-8 -*-
"""回填 DARTS/RSPS 完整 capabilities(含 search_steps_fields), 与 capabilities.py 模板对齐"""
from django.db import migrations

DARTS_CAPS_PATCH = {
    "search_steps": "epochs",
    "search_steps_fields": ["epochs"],
    "baseline_peers": ["rsps"],
}

RSPS_CAPS_PATCH = {
    "phases": ["search", "retrain"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_plus_samples",
    "search_steps_fields": ["warmup_epochs", "num_samples"],
    "baseline_peers": ["darts"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
}


def _merge_caps(existing, patch):
    caps = dict(existing or {})
    changed = False
    for key, val in patch.items():
        if key == "features":
            features = list(caps.get("features") or [])
            for feat in val:
                if feat not in features:
                    features.append(feat)
                    changed = True
            if changed:
                caps["features"] = features
            continue
        if caps.get(key) != val:
            caps[key] = val
            changed = True
    return caps, changed


def _backfill_capabilities(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    for code, patch in (("darts", DARTS_CAPS_PATCH), ("rsps", RSPS_CAPS_PATCH)):
        algo = NasAlgorithm.objects.filter(code=code).first()
        if not algo:
            continue
        caps, changed = _merge_caps(algo.capabilities, patch)
        if changed:
            algo.capabilities = caps
            algo.save(update_fields=["capabilities"])


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0019_baseline_peers_capabilities"),
    ]

    operations = [
        migrations.RunPython(_backfill_capabilities, migrations.RunPython.noop),
    ]
