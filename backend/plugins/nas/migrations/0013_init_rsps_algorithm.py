# -*- coding: utf-8 -*-
"""预置 RSPS 算法记录 (Random Search with Parameter Sharing baseline)"""
from django.db import migrations

RSPS_PARAMS_SCHEMA = {
    "warmup_epochs": {"label": "超网预热轮次", "type": "number", "default": 2, "min": 1},
    "num_samples": {"label": "随机采样架构数", "type": "number", "default": 8, "min": 1},
    "init_channels": {"label": "初始通道数", "type": "number", "default": 8, "min": 1},
    "layers": {"label": "网络层数", "type": "number", "default": 4, "min": 1},
    "learning_rate": {"label": "学习率", "type": "number", "default": 0.025, "step": 0.001},
    "batch_size": {"label": "批大小", "type": "number", "default": 64, "min": 1},
    "weight_decay": {"label": "权重衰减", "type": "number", "default": 0.0003, "step": 0.0001},
    "momentum": {"label": "动量", "type": "number", "default": 0.9, "step": 0.05},
    "seed": {"label": "随机种子", "type": "number", "default": 2, "min": 0},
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

RSPS_DEFAULT_PARAMS = {
    "warmup_epochs": 2,
    "num_samples": 8,
    "init_channels": 8,
    "layers": 4,
    "learning_rate": 0.025,
    "batch_size": 64,
    "weight_decay": 0.0003,
    "momentum": 0.9,
    "seed": 2,
    "device": "auto",
    "max_batches": 8,
}

RSPS_RETRAIN_SCHEMA = {
    "epochs": {"label": "重训轮次", "type": "number", "default": 20, "min": 1},
    "init_channels": {"label": "初始通道数", "type": "number", "default": 8, "min": 1},
    "layers": {"label": "网络层数", "type": "number", "default": 4, "min": 2},
    "learning_rate": {"label": "学习率", "type": "number", "default": 0.025, "step": 0.001},
    "batch_size": {"label": "批大小", "type": "number", "default": 64, "min": 1},
    "weight_decay": {"label": "权重衰减", "type": "number", "default": 0.0003, "step": 0.0001},
    "drop_path_prob": {"label": "DropPath概率", "type": "number", "default": 0.2, "step": 0.05, "min": 0, "max": 1},
    "auxiliary": {"label": "辅助损失", "type": "boolean", "default": False},
    "cutout": {"label": "Cutout增强", "type": "boolean", "default": False},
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

RSPS_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_plus_samples",
    "search_steps_fields": ["warmup_epochs", "num_samples"],
    "baseline_peers": ["darts"],
}

RSPS_DESCRIPTION = (
    "随机搜索+参数共享(RSPS): DARTS 搜索空间上的 baseline。"
    "预热超网共享权重后, 随机采样多个 Genotype 并用共享权重在验证集评估, 取最优。"
    "支持重训、采样柱状图, 可与 DARTS 做 Baseline 对比。"
)

RSPS_RECORD = {
    "name": "RSPS",
    "category": "one_shot",
    "description": RSPS_DESCRIPTION,
    "paper": "DARTS baseline: Random Search with Parameter Sharing (Liu et al., ICLR 2019)",
    "framework": "pytorch",
    "entry": "nas.algorithms.rsps.runner",
    "supported_task_types": ["classification"],
    "capabilities": RSPS_CAPABILITIES,
    "status": True,
    "params_schema": RSPS_PARAMS_SCHEMA,
    "default_params": RSPS_DEFAULT_PARAMS,
    "retrain_params_schema": RSPS_RETRAIN_SCHEMA,
}


def _init_rsps(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    if NasAlgorithm.objects.filter(code="rsps").exists():
        return
    NasAlgorithm.objects.create(code="rsps", **RSPS_RECORD)


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0012_algorithm_capabilities_result_generic"),
    ]

    operations = [
        migrations.RunPython(_init_rsps, migrations.RunPython.noop),
    ]
