# -*- coding: utf-8 -*-
"""初始化贝叶斯/预测器算法: GP-BO, BANANAS, NPENAS; 类别扩展 bayesian/predictor"""
from django.db import migrations, models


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

_COMMON_DEFAULTS = {
    "init_channels": 8,
    "layers": 4,
    "learning_rate": 0.025,
    "momentum": 0.9,
    "weight_decay": 0.0003,
    "seed": 2,
    "device": "auto",
    "batch_size": 64,
    "tensorboard": False,
    "celery_queue": "",
    "num_workers": 0,
}

# ==================== GP-BO ====================

GP_BO_PARAMS_SCHEMA = {
    "warmup_epochs": {"label": "预热轮次", "type": "number", "default": 2, "min": 0},
    "num_iterations": {"label": "BO 迭代次数", "type": "number", "default": 20, "min": 1},
    "candidate_pool_size": {"label": "EI 候选池大小", "type": "number", "default": 64, "min": 2},
    "xi": {"label": "EI 探索系数", "type": "number", "default": 0.01, "step": 0.01, "min": 0},
    **_COMMON_SEARCH_FIELDS,
}

GP_BO_DEFAULT_PARAMS = {
    "warmup_epochs": 2,
    "num_iterations": 20,
    "candidate_pool_size": 64,
    "xi": 0.01,
    **_COMMON_DEFAULTS,
}

GP_BO_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_plus_bo_iterations",
    "search_steps_fields": ["warmup_epochs", "num_iterations"],
    "baseline_peers": ["random_search"],
}

GP_BO_RECORD = {
    "name": "Gaussian Process BO",
    "category": "bayesian",
    "description": (
        "高斯过程贝叶斯优化(GP-BO): 预热超网后, 用 GP 代理拟合已评估架构, "
        "EI 采集函数在随机+变异候选池上选点迭代。支持重训、BO 候选柱状图, 可与 Random Search 对比。"
    ),
    "paper": "Practical Bayesian Optimization of Machine Learning Algorithms (NeurIPS 2012)",
    "framework": "pytorch",
    "entry": "nas.algorithms.gp_bo.runner",
    "supported_task_types": ["classification"],
    "capabilities": GP_BO_CAPABILITIES,
    "status": True,
    "params_schema": GP_BO_PARAMS_SCHEMA,
    "default_params": GP_BO_DEFAULT_PARAMS,
    "retrain_params_schema": RETRAIN_SCHEMA,
}

# ==================== BANANAS ====================

BANANAS_PARAMS_SCHEMA = {
    "warmup_epochs": {"label": "预热轮次", "type": "number", "default": 2, "min": 0},
    "num_init": {"label": "初始随机架构数", "type": "number", "default": 8, "min": 1},
    "num_iterations": {"label": "采集优化迭代", "type": "number", "default": 20, "min": 1},
    "ensemble_size": {"label": "预测器集成成员数", "type": "number", "default": 3, "min": 1, "max": 10},
    "acq_pool_size": {"label": "采集候选池大小", "type": "number", "default": 64, "min": 2},
    "mutation_prob": {
        "label": "变异概率",
        "type": "number",
        "default": 0.5,
        "step": 0.05,
        "min": 0,
        "max": 1,
    },
    **_COMMON_SEARCH_FIELDS,
}

BANANAS_DEFAULT_PARAMS = {
    "warmup_epochs": 2,
    "num_init": 8,
    "num_iterations": 20,
    "ensemble_size": 3,
    "acq_pool_size": 64,
    "mutation_prob": 0.5,
    **_COMMON_DEFAULTS,
}

BANANAS_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_init_iterations",
    "search_steps_fields": ["warmup_epochs", "num_init", "num_iterations"],
    "baseline_peers": ["npenas"],
}

BANANAS_RECORD = {
    "name": "BANANAS",
    "category": "predictor",
    "description": (
        "BANANAS: MLP 集成神经预测器 + 变异式采集优化的贝叶斯架构搜索。"
        "初始随机集训练预测器, 每轮以预测均值最大化在候选池选点评估。支持重训与候选柱状图。"
    ),
    "paper": "BANANAS: Bayesian Optimization with Neural Architectures for Neural Architecture Search (NeurIPS 2021)",
    "framework": "pytorch",
    "entry": "nas.algorithms.bananas.runner",
    "supported_task_types": ["classification"],
    "capabilities": BANANAS_CAPABILITIES,
    "status": True,
    "params_schema": BANANAS_PARAMS_SCHEMA,
    "default_params": BANANAS_DEFAULT_PARAMS,
    "retrain_params_schema": RETRAIN_SCHEMA,
}

# ==================== NPENAS ====================

NPENAS_PARAMS_SCHEMA = {
    "warmup_epochs": {"label": "预热轮次", "type": "number", "default": 2, "min": 0},
    "population_size": {"label": "种群大小", "type": "number", "default": 8, "min": 2},
    "num_generations": {"label": "进化代数", "type": "number", "default": 20, "min": 1},
    "ensemble_size": {"label": "预测器集成成员数", "type": "number", "default": 3, "min": 1, "max": 10},
    "tournament_size": {"label": "锦标赛大小", "type": "number", "default": 3, "min": 2},
    "crossover_prob": {
        "label": "交叉概率",
        "type": "number",
        "default": 0.5,
        "step": 0.05,
        "min": 0,
        "max": 1,
    },
    "mutation_prob": {
        "label": "变异概率",
        "type": "number",
        "default": 0.3,
        "step": 0.05,
        "min": 0,
        "max": 1,
    },
    **_COMMON_SEARCH_FIELDS,
}

NPENAS_DEFAULT_PARAMS = {
    "warmup_epochs": 2,
    "population_size": 8,
    "num_generations": 20,
    "ensemble_size": 3,
    "tournament_size": 3,
    "crossover_prob": 0.5,
    "mutation_prob": 0.3,
    **_COMMON_DEFAULTS,
}

NPENAS_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_population_cycles",
    "search_steps_fields": ["warmup_epochs", "population_size", "num_generations"],
    "baseline_peers": ["bananas"],
}

NPENAS_RECORD = {
    "name": "NPENAS",
    "category": "predictor",
    "description": (
        "NPENAS: 神经预测器引导的进化架构搜索。集成预测器给种群打分, "
        "按预测分数锦标赛选父代交叉变异, 真实评估后精英保留。支持重训、进化候选柱状图。"
    ),
    "paper": "NPENAS: Neural Predictor Guided Evolution for Neural Architecture Search (IEEE TNNLS 2022)",
    "framework": "pytorch",
    "entry": "nas.algorithms.npenas.runner",
    "supported_task_types": ["classification"],
    "capabilities": NPENAS_CAPABILITIES,
    "status": True,
    "params_schema": NPENAS_PARAMS_SCHEMA,
    "default_params": NPENAS_DEFAULT_PARAMS,
    "retrain_params_schema": RETRAIN_SCHEMA,
}


ALL_ALGORITHMS = [
    ("gp_bo", GP_BO_RECORD),
    ("bananas", BANANAS_RECORD),
    ("npenas", NPENAS_RECORD),
]


def _init_algorithms(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    for code, record in ALL_ALGORITHMS:
        NasAlgorithm.objects.update_or_create(code=code, defaults=record)


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0047_init_zero_cost_algorithms"),
    ]

    operations = [
        migrations.AlterField(
            model_name="nasalgorithm",
            name="category",
            field=models.CharField(
                choices=[
                    ("differentiable", "可微分搜索"),
                    ("evolutionary", "进化搜索"),
                    ("bayesian", "贝叶斯优化"),
                    ("predictor", "预测器搜索"),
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