# -*- coding: utf-8 -*-
"""初始化/回填 RE (Regularized Evolution) 算法: 搜索参数、重训参数、capabilities"""
from django.db import migrations

RE_PARAMS_SCHEMA = {
    "warmup_epochs": {"label": "超网预热轮次", "type": "number", "default": 2, "min": 0},
    "population_size": {"label": "种群规模", "type": "number", "default": 8, "min": 1},
    "num_cycles": {
        "label": "进化轮数",
        "type": "number",
        "default": 20,
        "min": 1,
        "helper": "对应任务详情「轮次/进度」(不含预热与初始种群)",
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
        "helper": "架构评估阶段验证集 batch 上限, 加速 CPU 验证",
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

RE_DEFAULT_PARAMS = {
    "warmup_epochs": 2,
    "population_size": 8,
    "num_cycles": 20,
    "init_channels": 8,
    "layers": 4,
    "learning_rate": 0.025,
    "batch_size": 64,
    "weight_decay": 0.0003,
    "momentum": 0.9,
    "seed": 2,
    "device": "auto",
    "tensorboard": False,
    "celery_queue": "",
    "num_workers": 0,
}

RE_RETRAIN_SCHEMA = {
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

RE_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_population_cycles",
    "search_steps_fields": ["warmup_epochs", "population_size", "num_cycles"],
    "baseline_peers": ["rsps"],
}

RE_DESCRIPTION = (
    "正则化进化(RE): 在 DARTS Genotype 搜索空间上做 FIFO 种群进化。"
    "初始化种群后, 每轮取最老个体变异得到子代并评估入队, 迭代改进架构。"
    "支持重训、进化候选柱状图, 可与 RSPS 对比。"
)

RE_RECORD = {
    "name": "Regularized Evolution",
    "category": "evolutionary",
    "description": RE_DESCRIPTION,
    "paper": "Regularized Evolution for Image Classifier Architecture Search (Real et al., AAAI 2019)",
    "framework": "pytorch",
    "entry": "nas.algorithms.re.runner",
    "supported_task_types": ["classification"],
    "capabilities": RE_CAPABILITIES,
    "status": True,
    "params_schema": RE_PARAMS_SCHEMA,
    "default_params": RE_DEFAULT_PARAMS,
    "retrain_params_schema": RE_RETRAIN_SCHEMA,
}


def _init_re(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    algo = NasAlgorithm.objects.filter(code="re").first()
    if algo is None:
        NasAlgorithm.objects.create(code="re", **RE_RECORD)
        return

    algo.name = RE_RECORD["name"]
    algo.category = RE_RECORD["category"]
    algo.description = RE_DESCRIPTION
    algo.paper = RE_RECORD["paper"]
    algo.framework = RE_RECORD["framework"]
    algo.entry = RE_RECORD["entry"]
    algo.supported_task_types = RE_RECORD["supported_task_types"]
    algo.capabilities = RE_CAPABILITIES
    algo.params_schema = RE_PARAMS_SCHEMA
    algo.default_params = RE_DEFAULT_PARAMS
    algo.retrain_params_schema = RE_RETRAIN_SCHEMA
    algo.status = True
    algo.save()


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0027_snas_retrain_export_onnx"),
    ]

    operations = [
        migrations.RunPython(_init_re, migrations.RunPython.noop),
    ]
