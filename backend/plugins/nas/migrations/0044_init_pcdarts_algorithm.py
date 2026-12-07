# -*- coding: utf-8 -*-
"""初始化 PC-DARTS (Partial Connection DARTS) 算法"""
from django.db import migrations

_COMMON_SEARCH_FIELDS = {
    "init_channels": {"label": "初始通道数", "type": "number", "default": 16, "min": 1},
    "layers": {"label": "网络层数", "type": "number", "default": 8, "min": 1},
    "learning_rate": {"label": "权重学习率", "type": "number", "default": 0.025, "step": 0.001},
    "momentum": {"label": "动量", "type": "number", "default": 0.9, "step": 0.05},
    "weight_decay": {"label": "权重衰减", "type": "number", "default": 0.0003, "step": 0.0001},
    "batch_size": {"label": "批大小", "type": "number", "default": 64, "min": 1},
    "seed": {"label": "随机种子", "type": "number", "default": 2, "min": 0},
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
    "valid_max_batches": {
        "label": "验证 batch 上限",
        "type": "number",
        "min": 1,
        "placeholder": "留空=回退 max_batches",
    },
    "tensorboard": {
        "type": "boolean",
        "label": "TensorBoard",
        "default": False,
        "help": "写入 logs/nas/tensorboard/task_<id>/",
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
    },
}

PCDARTS_PARAMS_SCHEMA = {
    "epochs": {"label": "搜索轮次", "type": "number", "default": 50, "min": 1},
    "k": {
        "label": "部分连接数 k",
        "type": "number",
        "default": 4,
        "min": 1,
        "max": 8,
        "helper": "每个中间节点只从 k 个前驱中采样, 减少内存开销",
    },
    "first_order": {
        "label": "一阶近似",
        "type": "boolean",
        "default": False,
        "helper": "开启后省去虚拟权重更新与隐式梯度, CPU上约提速一倍",
    },
    "arch_learning_rate": {
        "label": "架构学习率",
        "type": "number",
        "default": 0.0003,
        "step": 0.0001,
        "helper": "Alpha/Beta 参数的 Adam 学习率",
    },
    "arch_weight_decay": {
        "label": "架构权重衰减",
        "type": "number",
        "default": 0.001,
        "step": 0.0001,
    },
    **_COMMON_SEARCH_FIELDS,
}

PCDARTS_DEFAULT_PARAMS = {
    "epochs": 50,
    "k": 4,
    "first_order": False,
    "arch_learning_rate": 0.0003,
    "arch_weight_decay": 0.001,
    "init_channels": 16,
    "layers": 8,
    "learning_rate": 0.025,
    "momentum": 0.9,
    "weight_decay": 0.0003,
    "batch_size": 64,
    "seed": 2,
    "device": "auto",
    "tensorboard": False,
    "celery_queue": "",
    "num_workers": 0,
}

RETRAIN_SCHEMA = {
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

PCDARTS_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "alpha_evolution"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "epochs",
    "search_steps_fields": ["epochs"],
    "baseline_peers": ["darts", "snas"],
}

PCDARTS_RECORD = {
    "name": "PC-DARTS",
    "category": "differentiable",
    "description": (
        "部分连接可微分搜索(PC-DARTS): DARTS 的内存高效改进版。"
        "部分连接(每节点只采样 k 个前驱) + 边归一化(beta 参数), 显著降低显存占用。"
        "与 DARTS 共用 Genotype 搜索空间、重训与架构可视化。"
    ),
    "paper": "PC-DARTS: Partial Channel Connections for Memory-Efficient Differentiable Architecture Search (ICLR 2020)",
    "framework": "pytorch",
    "entry": "nas.algorithms.pcdarts.runner",
    "supported_task_types": ["classification"],
    "capabilities": PCDARTS_CAPABILITIES,
    "status": True,
    "params_schema": PCDARTS_PARAMS_SCHEMA,
    "default_params": PCDARTS_DEFAULT_PARAMS,
    "retrain_params_schema": RETRAIN_SCHEMA,
}


def _upsert_algorithm(NasAlgorithm, code, record):
    algo = NasAlgorithm.objects.filter(code=code).first()
    if algo is None:
        NasAlgorithm.objects.create(code=code, **record)
        return
    for key, val in record.items():
        setattr(algo, key, val)
    algo.save()


def _init_pcdarts(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    _upsert_algorithm(NasAlgorithm, "pcdarts", PCDARTS_RECORD)


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0043_init_amoebanet_mnasnet_algorithms"),
    ]

    operations = [
        migrations.RunPython(_init_pcdarts, migrations.RunPython.noop),
    ]
