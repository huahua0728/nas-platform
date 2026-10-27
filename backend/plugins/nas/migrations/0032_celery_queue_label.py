# -*- coding: utf-8 -*-
"""celery_queue 参数标签: Celery 队列 -> 队列"""
from django.db import migrations

NEW_LABEL = "队列"


def _patch_schema(schema):
    if not schema:
        return schema, False
    field = schema.get("celery_queue")
    if not isinstance(field, dict):
        return schema, False
    if field.get("label") == NEW_LABEL:
        return schema, False
    next_schema = dict(schema)
    next_schema["celery_queue"] = {**field, "label": NEW_LABEL}
    return next_schema, True


def _patch_celery_queue_label(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    for algo in NasAlgorithm.objects.all():
        updates = {}
        for attr in ("params_schema", "retrain_params_schema"):
            patched, changed = _patch_schema(getattr(algo, attr) or {})
            if changed:
                updates[attr] = patched
        if updates:
            for attr, value in updates.items():
                setattr(algo, attr, value)
            algo.save(update_fields=list(updates.keys()))


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0031_batch_param_labels_zh"),
    ]

    operations = [
        migrations.RunPython(_patch_celery_queue_label, migrations.RunPython.noop),
    ]
