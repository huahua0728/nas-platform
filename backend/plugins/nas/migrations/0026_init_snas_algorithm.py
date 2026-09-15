# -*- coding: utf-8 -*-
"""初始化/回填 SNAS 算法: 搜索参数、重训参数、capabilities"""
from django.db import migrations

SNAS_PARAMS_SCHEMA = {
    "epochs": {"label": "搜索轮次", "type": "number", "default": 50, "min": 1},
    "init_channels": {"label": "初始通道数", "type": "number", "default": 16, "min": 1},
    "layers": {"label": "网络层数", "type": "number", "default": 8, "min": 1},
    "learning_rate": {"label": "权重学习率", "type": "number", "default": 0.025, "step": 0.001},
    "arch_learning_rate": {
        "label": "架构学习率",
        "type": "number",
        "default": 0.0003,
        "step": 0.0001,
        "helper": "SNAS 架构参数 (Concrete 分布) 学习率",
    },
    "momentum": {"label": "动量", "type": "number", "default": 0.9, "step": 0.05},
    "weight_decay": {"label": "权重衰减", "type": "number", "default": 0.0003, "step": 0.0001},
    "temperature": {
        "label": "Concrete 温度",
        "type": "number",
        "default": 1.0,
        "step": 0.1,
        "min": 0.1,
        "helper": "Gumbel/Concrete 采样温度, 实现时可做退火",
    },
    "batch_size": {"label": "批大小", "type": "number", "default": 96, "min": 1},
    "device": {
        "label": "计算设备",
        "type": "select",
        "options": ["auto", "cuda", "mps", "cpu"],
        "default": "auto",
    },
    "seed": {"label": "随机种子", "type": "number", "default": 2, "min": 0},
    "max_batches": {
        "label": "每轮最大 batch 数",
        "type": "number",
        "min": 1,
        "placeholder": "留空=不限制(CPU快速验证用)",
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

SNAS_DEFAULT_PARAMS = {
    "epochs": 50,
    "init_channels": 16,
    "layers": 8,
    "learning_rate": 0.025,
    "arch_learning_rate": 0.0003,
    "momentum": 0.9,
    "weight_decay": 0.0003,
    "temperature": 1.0,
    "batch_size": 96,
    "device": "auto",
    "seed": 2,
    "tensorboard": False,
    "celery_queue": "",
    "num_workers": 0,
}

SNAS_RETRAIN_SCHEMA = {
    "epochs": {"label": "重训轮次", "type": "number", "default": 100, "min": 1},
    "init_channels": {"label": "初始通道数", "type": "number", "default": 36, "min": 1},
    "layers": {"label": "网络层数", "type": "number", "default": 20, "min": 2},
    "learning_rate": {"label": "学习率", "type": "number", "default": 0.025, "step": 0.001},
    "batch_size": {"label": "批大小", "type": "number", "default": 96, "min": 1},
    "weight_decay": {"label": "权重衰减", "type": "number", "default": 0.0003, "step": 0.0001},
    "drop_path_prob": {"label": "DropPath 概率", "type": "number", "default": 0.2, "step": 0.05, "min": 0, "max": 1},
    "auxiliary": {"label": "辅助损失", "type": "boolean", "default": True},
    "cutout": {"label": "Cutout 增强", "type": "boolean", "default": True},
    "device": {
        "label": "计算设备",
        "type": "select",
        "options": ["auto", "cuda", "mps", "cpu"],
        "default": "auto",
    },
    "max_batches": {
        "label": "每轮最大 batch 数",
        "type": "number",
        "min": 1,
        "placeholder": "留空=不限制(CPU快速验证用)",
    },
    "tensorboard": {"type": "boolean", "label": "TensorBoard", "default": False},
    "celery_queue": {"type": "string", "label": "Celery 队列", "default": ""},
    "num_workers": {"type": "number", "label": "DataLoader workers", "default": 0, "min": 0, "max": 8},
    "export_onnx": {
        "type": "boolean",
        "label": "导出 ONNX",
        "default": False,
        "help": "重训完成后额外导出 ONNX 模型(供部署/推理)",
    },
}

SNAS_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "metric_extra"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "epochs",
    "search_steps_fields": ["epochs"],
    "baseline_peers": ["darts"],
}

SNAS_DESCRIPTION = (
    "随机可微搜索(SNAS): Gumbel-Softmax 采样离散架构, 单层联合优化权重与架构参数。"
    "与 DARTS 共用 Genotype 搜索空间、重训与架构可视化。"
)

SNAS_RECORD = {
    "name": "SNAS",
    "category": "differentiable",
    "description": SNAS_DESCRIPTION,
    "paper": "SNAS: Stochastic Neural Architecture Search (ICLR 2019)",
    "framework": "pytorch",
    "entry": "nas.algorithms.snas.runner",
    "supported_task_types": ["classification"],
    "capabilities": SNAS_CAPABILITIES,
    "status": True,
    "params_schema": SNAS_PARAMS_SCHEMA,
    "default_params": SNAS_DEFAULT_PARAMS,
    "retrain_params_schema": SNAS_RETRAIN_SCHEMA,
}


def _init_snas(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    algo = NasAlgorithm.objects.filter(code="snas").first()
    if algo is None:
        NasAlgorithm.objects.create(code="snas", **SNAS_RECORD)
        return
    algo.name = SNAS_RECORD["name"]
    algo.category = SNAS_RECORD["category"]
    algo.description = SNAS_DESCRIPTION
    algo.paper = SNAS_RECORD["paper"]
    algo.framework = SNAS_RECORD["framework"]
    algo.entry = SNAS_RECORD["entry"]
    algo.supported_task_types = SNAS_RECORD["supported_task_types"]
    algo.capabilities = SNAS_CAPABILITIES
    algo.params_schema = SNAS_PARAMS_SCHEMA
    algo.default_params = SNAS_DEFAULT_PARAMS
    algo.retrain_params_schema = SNAS_RETRAIN_SCHEMA
    algo.status = True
    algo.save()


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0025_re_search_steps"),
    ]

    operations = [
        migrations.RunPython(_init_snas, migrations.RunPython.noop),
    ]
