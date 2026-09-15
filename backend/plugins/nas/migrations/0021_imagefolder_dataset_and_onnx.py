# -*- coding: utf-8 -*-
"""ImageFolder 自定义数据集模板 + DARTS/RSPS 重训 export_onnx 参数"""
from django.db import migrations

IMAGEFOLDER_RECORD = {
    "name": "ImageFolder 自定义",
    "code": "imagefolder",
    "task_type": "classification",
    "path": "",
    "num_classes": 10,
    "image_size": 224,
    "status": True,
    "description": (
        "本地 ImageFolder 格式: path/train/<类名>/ 与 path/test/<类名>/。"
        "path 必填; 可在数据集管理中复制本记录并改 code 为 imagefolder_xxx 以注册多个自定义集。"
    ),
}

EXPORT_ONNX_FIELD = {
    "export_onnx": {
        "type": "boolean",
        "label": "导出 ONNX",
        "default": False,
        "help": "重训完成后额外导出 ONNX 模型(供部署/推理)",
    },
}


def _init_imagefolder(apps, schema_editor):
    NasDataset = apps.get_model("nas", "NasDataset")
    if not NasDataset.objects.filter(code="imagefolder").exists():
        NasDataset.objects.create(**IMAGEFOLDER_RECORD)


def _patch_retrain_schema(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    for code in ("darts", "rsps"):
        algo = NasAlgorithm.objects.filter(code=code).first()
        if not algo:
            continue
        schema = dict(algo.retrain_params_schema or {})
        if "export_onnx" not in schema:
            schema.update(EXPORT_ONNX_FIELD)
            algo.retrain_params_schema = schema
            algo.save(update_fields=["retrain_params_schema"])


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0020_rsps_capabilities_complete"),
    ]

    operations = [
        migrations.RunPython(_init_imagefolder, migrations.RunPython.noop),
        migrations.RunPython(_patch_retrain_schema, migrations.RunPython.noop),
    ]
