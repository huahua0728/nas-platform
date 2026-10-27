# -*- coding: utf-8 -*-
"""初始化 AmoebaNet / MnasNet (Google 经典 NAS) 算法"""
from django.db import migrations

_COMMON_SEARCH_FIELDS = {
    "init_channels": {"label": "初始通道数", "type": "number", "default": 8, "min": 1},
    "layers": {"label": "网络层数", "type": "number", "default": 4, "min": 1},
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

AMOEBANET_PARAMS_SCHEMA = {
    "warmup_epochs": {"label": "超网预热轮次", "type": "number", "default": 2, "min": 0},
    "population_size": {"label": "种群规模", "type": "number", "default": 8, "min": 1},
    "num_cycles": {
        "label": "进化轮次",
        "type": "number",
        "default": 20,
        "min": 1,
        "helper": "Regularized Evolution 迭代次数(不含初始化种群)",
    },
    "tournament_size": {
        "label": "锦标赛规模",
        "type": "number",
        "default": 3,
        "min": 2,
        "helper": "每轮从种群随机抽取若干个体, 取验证精度最高者作为父代",
    },
    **_COMMON_SEARCH_FIELDS,
}

AMOEBANET_DEFAULT_PARAMS = {
    "warmup_epochs": 2,
    "population_size": 8,
    "num_cycles": 20,
    "tournament_size": 3,
    "init_channels": 8,
    "layers": 4,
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

_MNAS_RL_FIELDS = {
    "controller_lr": {
        "label": "控制器学习率",
        "type": "number",
        "default": 0.00035,
        "step": 0.00005,
        "helper": "RL 控制器 Adam 学习率",
    },
    "baseline_decay": {
        "label": "Reward 基线衰减",
        "type": "number",
        "default": 0.95,
        "step": 0.01,
        "min": 0,
        "max": 1,
        "helper": "REINFORCE baseline EMA 系数",
    },
    "params_penalty": {
        "label": "参数量惩罚系数",
        "type": "number",
        "default": 0.5,
        "step": 0.1,
        "min": 0,
        "helper": "复合 reward 中对 params_m 的惩罚权重",
    },
    "flops_penalty": {
        "label": "FLOPs 惩罚系数",
        "type": "number",
        "default": 0.5,
        "step": 0.1,
        "min": 0,
        "helper": "复合 reward 中对 flops_m 的惩罚权重",
    },
    "target_params_m": {
        "label": "目标参数量(M)",
        "type": "number",
        "default": 1.0,
        "step": 0.1,
        "min": 0.01,
        "helper": "参数量惩罚归一化基准(百万参数)",
    },
    "target_flops_m": {
        "label": "目标 FLOPs(M)",
        "type": "number",
        "default": 50.0,
        "step": 1.0,
        "min": 0.01,
        "helper": "FLOPs 惩罚归一化基准(MFLOPs)",
    },
}

MNASNET_PARAMS_SCHEMA = {
    "warmup_epochs": {"label": "超网预热轮次", "type": "number", "default": 2, "min": 0},
    "controller_steps": {
        "label": "控制器搜索步数",
        "type": "number",
        "default": 20,
        "min": 1,
        "helper": "多目标 REINFORCE 更新控制器步数(不含预热)",
    },
    "train_batches_per_step": {
        "label": "每步训练 batch 数",
        "type": "number",
        "default": 4,
        "min": 1,
        "helper": "每步采样子架构后在训练集上更新的 batch 数",
    },
    **_MNAS_RL_FIELDS,
    **_COMMON_SEARCH_FIELDS,
}

MNASNET_DEFAULT_PARAMS = {
    "warmup_epochs": 2,
    "controller_steps": 20,
    "train_batches_per_step": 4,
    "controller_lr": 0.00035,
    "baseline_decay": 0.95,
    "params_penalty": 0.5,
    "flops_penalty": 0.5,
    "target_params_m": 1.0,
    "target_flops_m": 50.0,
    "init_channels": 8,
    "layers": 4,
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

AMOEBANET_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_population_cycles",
    "search_steps_fields": ["warmup_epochs", "population_size", "num_cycles"],
    "baseline_peers": ["re"],
}

MNASNET_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_plus_controller_steps",
    "search_steps_fields": ["warmup_epochs", "controller_steps"],
    "baseline_peers": ["enas"],
}

AMOEBANET_RECORD = {
    "name": "AmoebaNet",
    "category": "evolutionary",
    "description": (
        "AmoebaNet (Google): Regularized Evolution + 锦标赛父代选择。"
        "在 DARTS 搜索空间上进化搜索, 与 RE 的 FIFO 策略形成对比, 支持重训与架构图。"
    ),
    "paper": "Regularized Evolution for Image Classifier Architecture Search (CVPR 2019)",
    "framework": "pytorch",
    "entry": "nas.algorithms.amoebanet.runner",
    "supported_task_types": ["classification"],
    "capabilities": AMOEBANET_CAPABILITIES,
    "status": True,
    "params_schema": AMOEBANET_PARAMS_SCHEMA,
    "default_params": AMOEBANET_DEFAULT_PARAMS,
    "retrain_params_schema": RETRAIN_SCHEMA,
}

MNASNET_RECORD = {
    "name": "MnasNet",
    "category": "reinforcement",
    "description": (
        "MnasNet (Google): 多目标 RL 架构搜索, 在精度与参数量/FLOPs 间权衡。"
        "RL 控制器 + 权重共享, 复合 reward 驱动搜索, 支持重训/架构图, 可与 ENAS 对比。"
    ),
    "paper": "MnasNet: Platform-Aware Neural Architecture Search for Mobile (CVPR 2019)",
    "framework": "pytorch",
    "entry": "nas.algorithms.mnasnet.runner",
    "supported_task_types": ["classification"],
    "capabilities": MNASNET_CAPABILITIES,
    "status": True,
    "params_schema": MNASNET_PARAMS_SCHEMA,
    "default_params": MNASNET_DEFAULT_PARAMS,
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


def _init_amoebanet_mnasnet(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    _upsert_algorithm(NasAlgorithm, "amoebanet", AMOEBANET_RECORD)
    _upsert_algorithm(NasAlgorithm, "mnasnet", MNASNET_RECORD)


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0042_fix_enas_nasnet_category"),
    ]

    operations = [
        migrations.RunPython(_init_amoebanet_mnasnet, migrations.RunPython.noop),
    ]
