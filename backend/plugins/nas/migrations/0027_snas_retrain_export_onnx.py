# -*- coding: utf-8 -*-
"""SNAS 重训参数补全 export_onnx(与 DARTS/RSPS 对齐)"""
from django.db import migrations

EXPORT_ONNX_FIELD = {
    "export_onnx": {
        "type": "boolean",
        "label": "导出 ONNX",
        "default": False,
        "help": "重训完成后额外导出 ONNX 模型(供部署/推理)",
    },
}


def _patch_snas_retrain_schema(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    algo = NasAlgorithm.objects.filter(code="snas").first()
    if not algo:
        return
    schema = dict(algo.retrain_params_schema or {})
    if "export_onnx" not in schema:
        schema.update(EXPORT_ONNX_FIELD)
        algo.retrain_params_schema = schema
        algo.save(update_fields=["retrain_params_schema"])


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0026_init_snas_algorithm"),
    ]

    operations = [
        migrations.RunPython(_patch_snas_retrain_schema, migrations.RunPython.noop),
    ]
