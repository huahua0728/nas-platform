# -*- coding: utf-8 -*-
"""
初始化DARTS算法记录(新环境必需), 并为存量记录补充 first_order/device 参数
- 新环境: migrate 后DARTS算法开箱即用(含完整参数定义)
- 存量环境: 仅补充缺失的新参数定义, 保留用户通过界面做的其他定制
"""
from django.db import migrations

# 本次新增参数: 一阶近似开关(提速) 与 计算设备选择
NEW_PARAM_SCHEMA = {
    "first_order": {"label": "一阶近似", "type": "boolean", "default": False},
    "device": {
        "label": "计算设备",
        "type": "select",
        "options": ["auto", "cuda", "mps", "cpu"],
        "default": "auto",
    },
}
NEW_PARAM_DEFAULTS = {"first_order": False, "device": "auto"}

# 新环境创建记录用的完整参数定义(与存量线上记录一致并含新参数)
FULL_PARAMS_SCHEMA = {
    "epochs": {"label": "搜索轮次", "type": "number", "default": 50, "min": 1},
    "init_channels": {"label": "初始通道数", "type": "number", "default": 16, "min": 1},
    "layers": {"label": "网络层数", "type": "number", "default": 8, "min": 1},
    "learning_rate": {"label": "学习率", "type": "number", "default": 0.025, "step": 0.001},
    "batch_size": {"label": "批大小", "type": "number", "default": 96, "min": 1},
    "weight_decay": {"label": "权重衰减", "type": "number", "default": 0.0003, "step": 0.0001},
    "first_order": {"label": "一阶近似", "type": "boolean", "default": False},
    "device": {
        "label": "计算设备",
        "type": "select",
        "options": ["auto", "cuda", "mps", "cpu"],
        "default": "auto",
    },
    "max_batches": {
        "label": "每轮最大batch数",
        "type": "number",
        "min": 1,
        "placeholder": "留空=不限制(CPU快速验证用)",
    },
}
FULL_DEFAULT_PARAMS = {
    "epochs": 50,
    "init_channels": 16,
    "layers": 8,
    "learning_rate": 0.025,
    "batch_size": 96,
    "weight_decay": 0.0003,
    "first_order": False,
    "device": "auto",
}

DARTS_DESCRIPTION = (
    "可微分架构搜索: 在 DARTS 超网上用梯度下降联合优化结构与权重, 输出 Genotype。"
    "支持搜索/重训/架构演化图/ONNX 导出。"
)

DARTS_RECORD = {
    "name": "DARTS",
    "category": "differentiable",
    "description": DARTS_DESCRIPTION,
    "paper": "DARTS: Differentiable Architecture Search (ICLR 2019)",
    "framework": "pytorch",
    "entry": "nas.algorithms.darts.runner",
    "supported_task_types": ["classification"],
    "status": True,
}


def _init_darts(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    algo = NasAlgorithm.objects.filter(code="darts").first()
    if algo is None:
        NasAlgorithm.objects.create(
            code="darts",
            params_schema=FULL_PARAMS_SCHEMA,
            default_params=FULL_DEFAULT_PARAMS,
            **DARTS_RECORD,
        )
        return

    schema = dict(algo.params_schema or {})
    defaults = dict(algo.default_params or {})
    changed = False
    for key, rule in NEW_PARAM_SCHEMA.items():
        if key not in schema:
            schema[key] = rule
            changed = True
    for key, value in NEW_PARAM_DEFAULTS.items():
        if key not in defaults:
            defaults[key] = value
            changed = True
    if changed:
        algo.params_schema = schema
        algo.default_params = defaults
        algo.save(update_fields=["params_schema", "default_params"])


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0004_nasalgorithm_supported_task_types"),
    ]

    operations = [
        migrations.RunPython(_init_darts, migrations.RunPython.noop),
    ]
