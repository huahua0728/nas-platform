# -*- coding: utf-8 -*-
"""初始化零成本代理算法: SynFlow / NASWOT / SNIP / GraSP, 并新增 zero_cost 算法类别"""
from django.db import migrations, models


_SEARCH_FIELDS = {
    "num_samples": {"label": "候选架构数量", "type": "number", "default": 20, "min": 1},
    "init_channels": {"label": "初始通道数", "type": "number", "default": 8, "min": 1},
    "layers": {"label": "网络层数", "type": "number", "default": 4, "min": 1},
    "batch_size": {"label": "批大小(代理评估用)", "type": "number", "default": 64, "min": 1},
    "seed": {"label": "随机种子", "type": "number", "default": 2, "min": 0},
    "device": {
        "label": "计算设备",
        "type": "select",
        "options": ["auto", "cuda", "mps", "cpu"],
        "default": "auto",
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

_DEFAULT_PARAMS = {
    "num_samples": 20,
    "init_channels": 8,
    "layers": 4,
    "batch_size": 64,
    "seed": 2,
    "device": "auto",
    "tensorboard": False,
    "celery_queue": "",
    "num_workers": 0,
}

_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "num_samples",
    "search_steps_fields": ["num_samples"],
    "baseline_peers": [],
}

_RETRAIN_SCHEMA = {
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

ALGORITHMS = [
    (
        "synflow",
        "SynFlow",
        "Pruning neural networks without any data by iteratively conserving synaptic flow (NeurIPS 2020)",
        "SynFlow: 零成本代理, 无需任何数据与训练。"
        "全 1 输入下迭代保持突触流, 以 sum|grad*weight| 为候选架构打分排序。"
        "分数非精度, 支持重训验证与架构图。",
    ),
    (
        "naswot",
        "NASWOT",
        "Neural Architecture Search without Training (ICML 2021)",
        "NASWOT: 零成本代理, 无需训练。单 batch 前向收集 ReLU 二值激活码, "
        "以各层 Hamming 距离核矩阵 logdet 之和衡量激活多样性并排序候选架构。"
        "分数非精度, 支持重训验证与架构图。",
    ),
    (
        "snip",
        "SNIP",
        "SNIP: Single-shot Network Pruning based on Connection Sensitivity (ICLR 2019)",
        "SNIP: 零成本代理, 无需训练。单 batch 损失反传, "
        "以连接敏感度 sum|grad*weight| 为候选架构打分排序。"
        "分数非精度, 支持重训验证与架构图。",
    ),
    (
        "grasp",
        "GraSP",
        "Picking Winning Tickets Before Training by Preserving Gradient Flow (ICLR 2020)",
        "GraSP: 零成本代理, 无需训练。单 batch 计算 Hessian-梯度积, "
        "以梯度流保持能力 -sum(weight*Hg) 为候选架构打分排序。"
        "分数非精度, 支持重训验证与架构图。",
    ),
]


def _init_algorithms(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    for code, name, paper, description in ALGORITHMS:
        NasAlgorithm.objects.update_or_create(
            code=code,
            defaults={
                "name": name,
                "category": "zero_cost",
                "description": description,
                "paper": paper,
                "framework": "pytorch",
                "entry": f"nas.algorithms.{code}.runner",
                "supported_task_types": ["classification"],
                "capabilities": _CAPABILITIES,
                "status": True,
                "params_schema": _SEARCH_FIELDS,
                "default_params": _DEFAULT_PARAMS,
                "retrain_params_schema": _RETRAIN_SCHEMA,
            },
        )


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0046_init_p0p1_algorithms"),
    ]

    operations = [
        migrations.AlterField(
            model_name="nasalgorithm",
            name="category",
            field=models.CharField(
                choices=[
                    ("differentiable", "可微分搜索"),
                    ("evolutionary", "进化搜索"),
                    ("one_shot", "一次性/超网"),
                    ("reinforcement", "强化学习"),
                    ("zero_cost", "零成本代理"),
                    ("other", "其他"),
                ],
                default="differentiable",
                max_length=32,
                verbose_name="算法类别",
            ),
        ),
        migrations.RunPython(_init_algorithms, migrations.RunPython.noop),
    ]