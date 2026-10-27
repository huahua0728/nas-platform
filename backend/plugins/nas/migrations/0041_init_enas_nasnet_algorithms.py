# -*- coding: utf-8 -*-
"""初始化 ENAS / NASNet (Google 经典 RL-NAS) 算法"""
from django.db import migrations

_COMMON_SEARCH_FIELDS = {
    "init_channels": {"label": "初始通道数", "type": "number", "default": 8, "min": 1},
    "layers": {"label": "网络层数", "type": "number", "default": 4, "min": 1},
    "learning_rate": {"label": "权重学习率", "type": "number", "default": 0.025, "step": 0.001},
    "controller_lr": {
        "label": "控制器学习率",
        "type": "number",
        "default": 0.00035,
        "step": 0.00005,
        "helper": "RL 控制器 Adam 学习率",
    },
    "momentum": {"label": "动量", "type": "number", "default": 0.9, "step": 0.05},
    "weight_decay": {"label": "权重衰减", "type": "number", "default": 0.0003, "step": 0.0001},
    "baseline_decay": {
        "label": "Reward 基线衰减",
        "type": "number",
        "default": 0.95,
        "step": 0.01,
        "min": 0,
        "max": 1,
        "helper": "REINFORCE baseline EMA 系数",
    },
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

ENAS_PARAMS_SCHEMA = {
    "warmup_epochs": {"label": "超网预热轮次", "type": "number", "default": 2, "min": 0},
    "controller_steps": {
        "label": "控制器搜索步数",
        "type": "number",
        "default": 20,
        "min": 1,
        "helper": "REINFORCE 更新控制器步数(不含预热)",
    },
    "train_batches_per_step": {
        "label": "每步训练 batch 数",
        "type": "number",
        "default": 4,
        "min": 1,
        "helper": "每步采样子架构后在训练集上更新的 batch 数",
    },
    **_COMMON_SEARCH_FIELDS,
}

ENAS_DEFAULT_PARAMS = {
    "warmup_epochs": 2,
    "controller_steps": 20,
    "train_batches_per_step": 4,
    "init_channels": 8,
    "layers": 4,
    "learning_rate": 0.025,
    "controller_lr": 0.00035,
    "momentum": 0.9,
    "weight_decay": 0.0003,
    "baseline_decay": 0.95,
    "batch_size": 64,
    "seed": 2,
    "device": "auto",
    "tensorboard": False,
    "celery_queue": "",
    "num_workers": 0,
}

NASNET_PARAMS_SCHEMA = {
    "num_episodes": {
        "label": "RL Episode 数",
        "type": "number",
        "default": 20,
        "min": 1,
        "helper": "控制器采样-训练-评估循环次数",
    },
    "train_epochs_per_episode": {
        "label": "每 Episode 训练轮次",
        "type": "number",
        "default": 1,
        "min": 1,
        "helper": "每个 episode 在训练集上训练子网络的 epoch 数",
    },
    **_COMMON_SEARCH_FIELDS,
}

NASNET_DEFAULT_PARAMS = {
    "num_episodes": 20,
    "train_epochs_per_episode": 1,
    "init_channels": 8,
    "layers": 4,
    "learning_rate": 0.025,
    "controller_lr": 0.00035,
    "momentum": 0.9,
    "weight_decay": 0.0003,
    "baseline_decay": 0.95,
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

ENAS_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_plus_controller_steps",
    "search_steps_fields": ["warmup_epochs", "controller_steps"],
    "baseline_peers": ["nasnet"],
}

NASNET_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "num_episodes",
    "search_steps_fields": ["num_episodes"],
    "baseline_peers": ["enas"],
}

ENAS_RECORD = {
    "name": "ENAS",
    "category": "reinforcement",
    "description": (
        "高效架构搜索(ENAS, Google): RL 控制器 + 超网权重共享。"
        "预热后逐步采样子架构、训练共享权重并以验证精度更新控制器。"
        "支持搜索/重训/架构图, 可与 NASNet 对比。"
    ),
    "paper": "Efficient Neural Architecture Search via Parameter Sharing (ICML 2018)",
    "framework": "pytorch",
    "entry": "nas.algorithms.enas.runner",
    "supported_task_types": ["classification"],
    "capabilities": ENAS_CAPABILITIES,
    "status": True,
    "params_schema": ENAS_PARAMS_SCHEMA,
    "default_params": ENAS_DEFAULT_PARAMS,
    "retrain_params_schema": RETRAIN_SCHEMA,
}

NASNET_RECORD = {
    "name": "NASNet",
    "category": "reinforcement",
    "description": (
        "NASNet (Google): RL 控制器采样 cell 结构, 每 episode 训练子网络并以验证精度作 reward。"
        "经典强化学习 NAS 代表, 支持搜索/重训/架构图, 可与 ENAS 对比。"
    ),
    "paper": "Learning Transferable Architectures for Scalable Image Recognition (CVPR 2018)",
    "framework": "pytorch",
    "entry": "nas.algorithms.nasnet.runner",
    "supported_task_types": ["classification"],
    "capabilities": NASNET_CAPABILITIES,
    "status": True,
    "params_schema": NASNET_PARAMS_SCHEMA,
    "default_params": NASNET_DEFAULT_PARAMS,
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


def _init_enas_nasnet(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    _upsert_algorithm(NasAlgorithm, "enas", ENAS_RECORD)
    _upsert_algorithm(NasAlgorithm, "nasnet", NASNET_RECORD)


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0040_refresh_site_title_cache"),
    ]

    operations = [
        migrations.RunPython(_init_enas_nasnet, migrations.RunPython.noop),
    ]
