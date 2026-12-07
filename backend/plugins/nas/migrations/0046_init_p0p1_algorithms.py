# -*- coding: utf-8 -*-
"""初始化 P0+P1 算法: Random Search, Local Search, Genetic Algorithm, NSGA-II, MOEA/D"""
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


def _upsert_algorithm(NasAlgorithm, code, record):
    obj, created = NasAlgorithm.objects.update_or_create(
        code=code,
        defaults=record,
    )
    return obj, created


# ==================== Random Search ====================

RANDOM_SEARCH_PARAMS_SCHEMA = {
    "warmup_epochs": {"label": "预热轮次", "type": "number", "default": 2, "min": 0},
    "num_samples": {"label": "采样数量", "type": "number", "default": 20, "min": 1},
    **_COMMON_SEARCH_FIELDS,
}

RANDOM_SEARCH_DEFAULT_PARAMS = {
    "warmup_epochs": 2,
    "num_samples": 20,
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

RANDOM_SEARCH_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_plus_samples",
    "search_steps_fields": ["warmup_epochs", "num_samples"],
    "baseline_peers": ["rsps"],
}

RANDOM_SEARCH_RECORD = {
    "name": "Random Search",
    "category": "evolutionary",
    "description": (
        "随机搜索(Random Search): 所有 NAS 方法的标准 baseline。"
        "预热超网后纯随机采样 Genotype 并评估, 取最优。无进化/变异策略, 用于衡量其他算法的增益。"
    ),
    "paper": "Random Search for Hyper-Parameter Optimization (JMLR 2012)",
    "framework": "pytorch",
    "entry": "nas.algorithms.random_search.runner",
    "supported_task_types": ["classification"],
    "capabilities": RANDOM_SEARCH_CAPABILITIES,
    "status": True,
    "params_schema": RANDOM_SEARCH_PARAMS_SCHEMA,
    "default_params": RANDOM_SEARCH_DEFAULT_PARAMS,
    "retrain_params_schema": RETRAIN_SCHEMA,
}


# ==================== Local Search ====================

LOCAL_SEARCH_PARAMS_SCHEMA = {
    "warmup_epochs": {"label": "预热轮次", "type": "number", "default": 2, "min": 0},
    "num_iterations": {"label": "迭代次数", "type": "number", "default": 30, "min": 1},
    **_COMMON_SEARCH_FIELDS,
}

LOCAL_SEARCH_DEFAULT_PARAMS = {
    "warmup_epochs": 2,
    "num_iterations": 30,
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

LOCAL_SEARCH_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_plus_iterations",
    "search_steps_fields": ["warmup_epochs", "num_iterations"],
    "baseline_peers": ["random_search"],
}

LOCAL_SEARCH_RECORD = {
    "name": "Local Search",
    "category": "evolutionary",
    "description": (
        "局部搜索(Local Search): 从随机初始架构出发, 每轮对当前架构做邻域变异。"
        "若子代更优则替换, 否则保留当前解。简单贪心策略, 易陷入局部最优但实现轻量。"
    ),
    "paper": "Understanding Random Search in Neural Architecture Search (NeurIPS 2020 Workshop)",
    "framework": "pytorch",
    "entry": "nas.algorithms.local_search.runner",
    "supported_task_types": ["classification"],
    "capabilities": LOCAL_SEARCH_CAPABILITIES,
    "status": True,
    "params_schema": LOCAL_SEARCH_PARAMS_SCHEMA,
    "default_params": LOCAL_SEARCH_DEFAULT_PARAMS,
    "retrain_params_schema": RETRAIN_SCHEMA,
}


# ==================== Genetic Algorithm ====================

GA_PARAMS_SCHEMA = {
    "warmup_epochs": {"label": "预热轮次", "type": "number", "default": 2, "min": 0},
    "population_size": {"label": "种群大小", "type": "number", "default": 10, "min": 2},
    "num_generations": {"label": "进化代数", "type": "number", "default": 20, "min": 1},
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

GA_DEFAULT_PARAMS = {
    "warmup_epochs": 2,
    "population_size": 10,
    "num_generations": 20,
    "tournament_size": 3,
    "crossover_prob": 0.5,
    "mutation_prob": 0.3,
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

GA_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_population_generations",
    "search_steps_fields": ["warmup_epochs", "population_size", "num_generations"],
    "baseline_peers": ["re"],
}

GA_RECORD = {
    "name": "Genetic Algorithm",
    "category": "evolutionary",
    "description": (
        "遗传算法(GA): 锦标赛选择 + 交叉变异 + 精英保留的经典进化策略。"
        "在 DARTS Genotype 搜索空间上维护种群, 每代选父代交叉变异产生子代替换最差个体。"
    ),
    "paper": "Hierarchical Representations for Efficient Architecture Search (ICLR 2018)",
    "framework": "pytorch",
    "entry": "nas.algorithms.genetic_algorithm.runner",
    "supported_task_types": ["classification"],
    "capabilities": GA_CAPABILITIES,
    "status": True,
    "params_schema": GA_PARAMS_SCHEMA,
    "default_params": GA_DEFAULT_PARAMS,
    "retrain_params_schema": RETRAIN_SCHEMA,
}


# ==================== NSGA-II ====================

NSGA2_PARAMS_SCHEMA = {
    "warmup_epochs": {"label": "预热轮次", "type": "number", "default": 2, "min": 0},
    "population_size": {"label": "种群大小", "type": "number", "default": 20, "min": 4},
    "num_generations": {"label": "进化代数", "type": "number", "default": 30, "min": 1},
    "tournament_size": {"label": "锦标赛大小", "type": "number", "default": 2, "min": 2},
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

NSGA2_DEFAULT_PARAMS = {
    "warmup_epochs": 2,
    "population_size": 20,
    "num_generations": 30,
    "tournament_size": 2,
    "crossover_prob": 0.5,
    "mutation_prob": 0.3,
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

NSGA2_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics", "pareto_front"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_population_generations",
    "search_steps_fields": ["warmup_epochs", "population_size", "num_generations"],
    "baseline_peers": ["genetic_algorithm"],
}

NSGA2_RECORD = {
    "name": "NSGA-II",
    "category": "evolutionary",
    "description": (
        "NSGA-II: 非支配排序遗传算法, 同时优化精度(↑)与参数量(↓)。"
        "快速非支配排序 + 拥挤距离选择, 输出 Pareto 前沿供多目标决策。"
    ),
    "paper": "A Fast and Elitist Multiobjective Genetic Algorithm: NSGA-II (IEEE TEC 2002)",
    "framework": "pytorch",
    "entry": "nas.algorithms.nsga2.runner",
    "supported_task_types": ["classification"],
    "capabilities": NSGA2_CAPABILITIES,
    "status": True,
    "params_schema": NSGA2_PARAMS_SCHEMA,
    "default_params": NSGA2_DEFAULT_PARAMS,
    "retrain_params_schema": RETRAIN_SCHEMA,
}


# ==================== MOEA/D ====================

MOEAD_PARAMS_SCHEMA = {
    "warmup_epochs": {"label": "预热轮次", "type": "number", "default": 2, "min": 0},
    "population_size": {"label": "种群大小", "type": "number", "default": 20, "min": 4},
    "num_generations": {"label": "进化代数", "type": "number", "default": 30, "min": 1},
    "neighborhood_size": {"label": "邻域大小", "type": "number", "default": 5, "min": 2},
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

MOEAD_DEFAULT_PARAMS = {
    "warmup_epochs": 2,
    "population_size": 20,
    "num_generations": 30,
    "neighborhood_size": 5,
    "crossover_prob": 0.5,
    "mutation_prob": 0.3,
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

MOEAD_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics", "pareto_front"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_population_generations",
    "search_steps_fields": ["warmup_epochs", "population_size", "num_generations"],
    "baseline_peers": ["nsga2"],
}

MOEAD_RECORD = {
    "name": "MOEA/D",
    "category": "evolutionary",
    "description": (
        "MOEA/D: 基于分解的多目标进化算法, 同时优化精度(↑)与参数量(↓)。"
        "将多目标分解为多个单目标子问题, Tchebycheff 聚合 + 邻域协作进化, 输出 Pareto 前沿。"
    ),
    "paper": "MOEA/D: A Multiobjective Evolutionary Algorithm Based on Decomposition (IEEE TEC 2007)",
    "framework": "pytorch",
    "entry": "nas.algorithms.moead.runner",
    "supported_task_types": ["classification"],
    "capabilities": MOEAD_CAPABILITIES,
    "status": True,
    "params_schema": MOEAD_PARAMS_SCHEMA,
    "default_params": MOEAD_DEFAULT_PARAMS,
    "retrain_params_schema": RETRAIN_SCHEMA,
}


ALL_ALGORITHMS = [
    ("random_search", RANDOM_SEARCH_RECORD),
    ("local_search", LOCAL_SEARCH_RECORD),
    ("genetic_algorithm", GA_RECORD),
    ("nsga2", NSGA2_RECORD),
    ("moead", MOEAD_RECORD),
]


def _init_algorithms(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    for code, record in ALL_ALGORITHMS:
        _upsert_algorithm(NasAlgorithm, code, record)


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0045_init_drnas_algorithm"),
    ]

    operations = [
        migrations.RunPython(_init_algorithms, migrations.RunPython.noop),
    ]
