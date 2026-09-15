# -*- coding: utf-8 -*-
"""修复 RE 算法 device 参数: 补全 select options, 纠正 default_params 中的 false"""
from django.db import migrations

DEVICE_SCHEMA = {
    "label": "计算设备",
    "type": "select",
    "options": ["auto", "cuda", "mps", "cpu"],
    "default": "auto",
}


def fix_re_device(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    algo = NasAlgorithm.objects.filter(code="re").first()
    if not algo:
        return

    params_schema = dict(algo.params_schema or {})
    params_schema["device"] = {**DEVICE_SCHEMA, **(params_schema.get("device") or {})}
    params_schema["device"]["type"] = "select"
    params_schema["device"]["options"] = DEVICE_SCHEMA["options"]
    params_schema["device"]["default"] = "auto"

    retrain_schema = dict(algo.retrain_params_schema or {})
    retrain_schema["device"] = {**DEVICE_SCHEMA, **(retrain_schema.get("device") or {})}
    retrain_schema["device"]["type"] = "select"
    retrain_schema["device"]["options"] = DEVICE_SCHEMA["options"]
    retrain_schema["device"]["default"] = "auto"

    default_params = dict(algo.default_params or {})
    dev = default_params.get("device")
    if dev in (None, False, True) or dev not in DEVICE_SCHEMA["options"]:
        default_params["device"] = "auto"

    algo.params_schema = params_schema
    algo.retrain_params_schema = retrain_schema
    algo.default_params = default_params
    algo.save(update_fields=["params_schema", "retrain_params_schema", "default_params"])


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0023_restore_rsps_params_schema"),
    ]

    operations = [
        migrations.RunPython(fix_re_device, migrations.RunPython.noop),
    ]
