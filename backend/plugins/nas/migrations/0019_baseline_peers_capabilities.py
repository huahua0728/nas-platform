# -*- coding: utf-8 -*-
"""DARTS / RSPS capabilities: baseline_peers(与 capabilities.py 模板对齐)"""
from django.db import migrations

BASELINE_PEERS = {
    "darts": ["rsps"],
    "rsps": ["darts"],
}


def _patch_baseline_peers(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    for code, peers in BASELINE_PEERS.items():
        algo = NasAlgorithm.objects.filter(code=code).first()
        if not algo:
            continue
        caps = dict(algo.capabilities or {})
        if caps.get("baseline_peers"):
            continue
        caps["baseline_peers"] = peers
        algo.capabilities = caps
        algo.save(update_fields=["capabilities"])


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0018_rsps_valid_max_batches"),
    ]

    operations = [
        migrations.RunPython(_patch_baseline_peers, migrations.RunPython.noop),
    ]
