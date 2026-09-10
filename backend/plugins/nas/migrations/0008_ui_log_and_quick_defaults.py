# -*- coding: utf-8 -*-
"""
1. 侧边栏重新露出「日志管理 / 操作日志」
2. 将 DARTS 搜索/重训默认参数改为 CPU 快速验证规模
"""
from django.db import migrations

from nas.ui_config import apply_ui_customization

# 搜索: 少轮次 + 小网络 + 一阶近似 + 限制每轮 batch, CPU 数分钟内能出曲线
QUICK_SEARCH_DEFAULTS = {
    "epochs": 3,
    "init_channels": 8,
    "layers": 4,
    "batch_size": 32,
    "first_order": True,
    "max_batches": 8,
}

# 重训同样缩小, 避免默认 100 轮/36 通道在 CPU 上跑不动
QUICK_RETRAIN_DEFAULTS = {
    "epochs": 5,
    "init_channels": 8,
    "layers": 4,
    "batch_size": 32,
    "auxiliary": False,
    "max_batches": 8,
}


def _patch_schema_defaults(schema, updates):
    schema = dict(schema or {})
    for key, value in updates.items():
        rule = schema.get(key)
        if isinstance(rule, dict):
            schema[key] = dict(rule, default=value)
    return schema


def _forward(apps, schema_editor):
    apply_ui_customization(
        apps.get_model("system", "Menu"),
        apps.get_model("system", "SystemConfig"),
    )
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    algo = NasAlgorithm.objects.filter(code="darts").first()
    if algo is None:
        return
    defaults = dict(algo.default_params or {})
    defaults.update(QUICK_SEARCH_DEFAULTS)
    algo.default_params = defaults
    algo.params_schema = _patch_schema_defaults(algo.params_schema, QUICK_SEARCH_DEFAULTS)
    algo.retrain_params_schema = _patch_schema_defaults(algo.retrain_params_schema, QUICK_RETRAIN_DEFAULTS)
    algo.save(update_fields=["default_params", "params_schema", "retrain_params_schema"])


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0007_init_builtin_datasets"),
    ]

    operations = [
        migrations.RunPython(_forward, migrations.RunPython.noop),
    ]
