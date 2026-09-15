# -*- coding: utf-8 -*-
"""回填 RSPS 被误删的 params_schema / default_params 项(仅补缺失键, 不覆盖已有定制)"""
from django.db import migrations

RSPS_SEARCH_PARAMS_SCHEMA = {
    "warmup_epochs": {
        "label": "超网预热轮次",
        "type": "number",
        "default": 2,
        "min": 1,
        "helper": "预热阶段训练共享权重; 与「随机采样架构数」相加即为任务总步数(进度条)",
    },
    "num_samples": {
        "label": "随机采样架构数",
        "type": "number",
        "default": 8,
        "min": 1,
        "helper": "预热结束后随机评估的架构个数; 总步数 = 本项 + 超网预热轮次",
    },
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
    "valid_max_batches": {
        "label": "验证每步最大batch数",
        "type": "number",
        "min": 1,
        "placeholder": "留空=与训练 max_batches 相同; 可单独限制采样验证耗时",
        "helper": "仅限制预热 probe 与采样步在验证集上的 batch 数; 训练仍用 max_batches",
    },
    "tensorboard": {
        "type": "boolean",
        "label": "TensorBoard",
        "default": False,
        "help": "写入 logs/nas/tensorboard/task_<id>/, 可用 tensorboard --logdir 查看",
    },
    "celery_queue": {
        "type": "string",
        "label": "Celery 队列",
        "default": "",
        "help": "留空走默认队列; GPU Worker 示例: nas_gpu",
    },
    "num_workers": {
        "type": "number",
        "label": "DataLoader workers",
        "default": 0,
        "min": 0,
        "max": 8,
        "help": "Celery solo 下建议 0; 本地调试可设 2-4",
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
    "valid_max_batches": None,
}

RSPS_RETRAIN_PARAMS_SCHEMA = {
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
    "export_onnx": {
        "type": "boolean",
        "label": "导出 ONNX",
        "default": False,
        "help": "重训完成后额外导出 ONNX 模型(供部署/推理)",
    },
    "tensorboard": {
        "type": "boolean",
        "label": "TensorBoard",
        "default": False,
        "help": "写入 logs/nas/tensorboard/task_<id>/, 可用 tensorboard --logdir 查看",
    },
    "celery_queue": {
        "type": "string",
        "label": "Celery 队列",
        "default": "",
        "help": "留空走默认队列; GPU Worker 示例: nas_gpu",
    },
    "num_workers": {
        "type": "number",
        "label": "DataLoader workers",
        "default": 0,
        "min": 0,
        "max": 8,
        "help": "Celery solo 下建议 0; 本地调试可设 2-4",
    },
}


def _merge_missing(existing, canonical):
    merged = dict(existing or {})
    changed = False
    for key, rule in (canonical or {}).items():
        if key not in merged:
            merged[key] = dict(rule) if isinstance(rule, dict) else rule
            changed = True
    return merged, changed


def _restore_rsps_params(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    algo = NasAlgorithm.objects.filter(code="rsps").first()
    if not algo:
        return

    schema, schema_changed = _merge_missing(algo.params_schema, RSPS_SEARCH_PARAMS_SCHEMA)
    retrain_schema, retrain_changed = _merge_missing(algo.retrain_params_schema, RSPS_RETRAIN_PARAMS_SCHEMA)
    defaults, defaults_changed = _merge_missing(algo.default_params, RSPS_DEFAULT_PARAMS)

    if schema_changed or retrain_changed or defaults_changed:
        algo.params_schema = schema
        algo.retrain_params_schema = retrain_schema
        algo.default_params = defaults
        algo.save(update_fields=["params_schema", "retrain_params_schema", "default_params"])


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0022_experiment_group_and_advanced_params"),
    ]

    operations = [
        migrations.RunPython(_restore_rsps_params, migrations.RunPython.noop),
    ]
