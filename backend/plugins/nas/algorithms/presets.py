# -*- coding: utf-8 -*-
"""
内置算法参数预设目录(搜索/重训档位、提示文案)。
供 API preset_catalog 与前端 presets.ts 对齐, 减少双份常量漂移。
"""
from nas.algorithms.capabilities import algorithm_has_feature, get_effective_capabilities

PRESET_LABELS = {
    "quick": "快速验证(CPU)",
    "demo": "中间档(CPU)",
    "paper": "标准配置",
}

RETRAIN_SCALE_NOTE = (
    "搜索期常用小网络(如 8 通道/4 层)加速; paper 档重训使用 36 通道/20 层评估派生架构, "
    "与搜索 init_channels/layers 不同属正常设计, 重训时勿强行与搜索规模对齐。"
)

DARTS_PRESET_CATALOG = {
    "labels": PRESET_LABELS,
    "search": {
        "quick": {
            "epochs": 3,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "first_order": True,
            "max_batches": 8,
        },
        "demo": {
            "epochs": 15,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "first_order": True,
            "max_batches": 32,
        },
        "paper": {
            "epochs": 50,
            "init_channels": 16,
            "layers": 8,
            "batch_size": 96,
            "first_order": False,
            "max_batches": None,
        },
    },
    "retrain": {
        "quick": {
            "epochs": 5,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "auxiliary": False,
            "max_batches": 8,
        },
        "demo": {
            "epochs": 20,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "auxiliary": False,
            "max_batches": 32,
        },
        "paper": {
            "epochs": 100,
            "init_channels": 36,
            "layers": 20,
            "batch_size": 96,
            "auxiliary": True,
            "max_batches": None,
        },
    },
    "search_hints": {
        "quick": "少轮次/小网络, 数分钟内能看到曲线, 仅用于跑通流程",
        "demo": "15 轮、每轮 32 batch, CPU 约数十分钟, 架构权重能开始分开",
        "paper": "接近论文搜索规模(16 通道/8 层), CPU 上会很慢; 重训评估见 paper 档更大网络",
    },
    "retrain_hints": {
        "quick": "缩小网络与轮次, 用于先跑通重训流程",
        "demo": "20 轮、每轮 32 batch, CPU 可接受, 测试集精度比快速验证更有参考性",
        "paper": "接近论文评估规模(36 通道/20 层), 与搜索 paper 档网络规模不同, GPU 推荐",
    },
    "notes": {"retrain_scale": RETRAIN_SCALE_NOTE},
}

RSPS_PRESET_CATALOG = {
    "labels": PRESET_LABELS,
    "search": {
        "quick": {
            "warmup_epochs": 1,
            "num_samples": 4,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "max_batches": 4,
            "valid_max_batches": 2,
            "device": "cpu",
        },
        "demo": {
            "warmup_epochs": 2,
            "num_samples": 8,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "max_batches": 8,
            "valid_max_batches": 4,
            "device": "auto",
        },
        "paper": {
            "warmup_epochs": 25,
            "num_samples": 256,
            "init_channels": 16,
            "layers": 8,
            "batch_size": 96,
            "max_batches": None,
            "valid_max_batches": None,
            "device": "auto",
        },
    },
    "retrain": {
        "quick": {
            "epochs": 3,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "auxiliary": False,
            "max_batches": 4,
        },
        "demo": {
            "epochs": 20,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "auxiliary": False,
            "max_batches": 8,
        },
        "paper": {
            "epochs": 100,
            "init_channels": 36,
            "layers": 20,
            "batch_size": 96,
            "auxiliary": True,
            "max_batches": None,
        },
    },
    "search_hints": {
        "quick": "总 5 步(预热 1 + 采样 4), valid_max_batches=2 加速验证, CPU 数分钟跑通",
        "demo": "总 10 步(预热 2 + 采样 8), valid_max_batches=4, 小网络 CPU 可接受",
        "paper": "总 281 步(预热 25 + 采样 256), 搜索用小网(16/8); GPU 推荐, CPU 极慢",
    },
    "retrain_hints": {
        "quick": "3 轮小网络, 先跑通 RSPS 重训流程",
        "demo": "20 轮、每轮 8 batch, CPU 可接受, 测试集精度比快速验证更有参考性",
        "paper": "100 轮评估规模(36 通道/20 层), 与搜索 paper 档不同, GPU 推荐",
    },
    "notes": {"retrain_scale": RETRAIN_SCALE_NOTE},
}

SNAS_PRESET_CATALOG = {
    "labels": PRESET_LABELS,
    "search": {
        "quick": {
            "epochs": 3,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "arch_learning_rate": 0.0003,
            "temperature": 1.0,
            "max_batches": 8,
            "device": "cpu",
        },
        "demo": {
            "epochs": 15,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "arch_learning_rate": 0.0003,
            "temperature": 1.0,
            "max_batches": 32,
            "device": "auto",
        },
        "paper": {
            "epochs": 50,
            "init_channels": 16,
            "layers": 8,
            "batch_size": 96,
            "arch_learning_rate": 0.0003,
            "temperature": 1.0,
            "max_batches": None,
            "device": "auto",
        },
    },
    "retrain": DARTS_PRESET_CATALOG["retrain"],
    "search_hints": {
        "quick": "少轮次/小网络, 数分钟内能看到曲线, 仅用于跑通 SNAS 流程",
        "demo": "15 轮、每轮 32 batch, CPU 约数十分钟, 架构分布开始分化",
        "paper": "接近论文搜索规模(16 通道/8 层), CPU 上会很慢; 重训评估见 paper 档更大网络",
    },
    "retrain_hints": DARTS_PRESET_CATALOG["retrain_hints"],
    "notes": {"retrain_scale": RETRAIN_SCALE_NOTE},
}

RE_PRESET_CATALOG = {
    "labels": PRESET_LABELS,
    "search": {
        "quick": {
            "warmup_epochs": 1,
            "population_size": 4,
            "num_cycles": 4,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "max_batches": 4,
            "valid_max_batches": 2,
            "device": "cpu",
        },
        "demo": {
            "warmup_epochs": 2,
            "population_size": 8,
            "num_cycles": 12,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "max_batches": 8,
            "valid_max_batches": 4,
            "device": "auto",
        },
        "paper": {
            "warmup_epochs": 25,
            "population_size": 50,
            "num_cycles": 100,
            "init_channels": 16,
            "layers": 8,
            "batch_size": 96,
            "max_batches": None,
            "valid_max_batches": None,
            "device": "auto",
        },
    },
    "retrain": RSPS_PRESET_CATALOG["retrain"],
    "search_hints": {
        "quick": "总 9 步(预热 1 + 种群 4 + 进化 4), CPU 数分钟跑通 RE 流程",
        "demo": "总 22 步(预热 2 + 种群 8 + 进化 12), 小网络 CPU 可接受",
        "paper": "总 175 步(预热 25 + 种群 50 + 进化 100), 接近论文规模; GPU 推荐",
    },
    "retrain_hints": RSPS_PRESET_CATALOG["retrain_hints"],
    "notes": {"retrain_scale": RETRAIN_SCALE_NOTE},
}

ENAS_PRESET_CATALOG = {
    "labels": PRESET_LABELS,
    "search": {
        "quick": {
            "warmup_epochs": 1,
            "controller_steps": 4,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "train_batches_per_step": 2,
            "max_batches": 4,
            "valid_max_batches": 2,
            "device": "cpu",
        },
        "demo": {
            "warmup_epochs": 2,
            "controller_steps": 12,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "train_batches_per_step": 4,
            "max_batches": 8,
            "valid_max_batches": 4,
            "device": "auto",
        },
        "paper": {
            "warmup_epochs": 25,
            "controller_steps": 100,
            "init_channels": 16,
            "layers": 8,
            "batch_size": 96,
            "train_batches_per_step": 8,
            "max_batches": None,
            "valid_max_batches": None,
            "device": "auto",
        },
    },
    "retrain": RSPS_PRESET_CATALOG["retrain"],
    "search_hints": {
        "quick": "总 5 步(预热 1 + 控制器 4), CPU 数分钟跑通 ENAS 流程",
        "demo": "总 14 步(预热 2 + 控制器 12), 小网络 CPU 可接受",
        "paper": "总 125 步(预热 25 + 控制器 100), 接近论文规模; GPU 推荐",
    },
    "retrain_hints": RSPS_PRESET_CATALOG["retrain_hints"],
    "notes": {"retrain_scale": RETRAIN_SCALE_NOTE},
}

NASNET_PRESET_CATALOG = {
    "labels": PRESET_LABELS,
    "search": {
        "quick": {
            "num_episodes": 4,
            "train_epochs_per_episode": 1,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "max_batches": 4,
            "valid_max_batches": 2,
            "device": "cpu",
        },
        "demo": {
            "num_episodes": 12,
            "train_epochs_per_episode": 1,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "max_batches": 8,
            "valid_max_batches": 4,
            "device": "auto",
        },
        "paper": {
            "num_episodes": 100,
            "train_epochs_per_episode": 2,
            "init_channels": 16,
            "layers": 8,
            "batch_size": 96,
            "max_batches": None,
            "valid_max_batches": None,
            "device": "auto",
        },
    },
    "retrain": RSPS_PRESET_CATALOG["retrain"],
    "search_hints": {
        "quick": "4 个 RL episode, 每 episode 1 epoch, CPU 数分钟跑通 NASNet 流程",
        "demo": "12 个 episode, 小网络 CPU 可接受",
        "paper": "100 个 episode × 2 epoch, 接近经典 RL-NAS 规模; GPU 推荐",
    },
    "retrain_hints": RSPS_PRESET_CATALOG["retrain_hints"],
    "notes": {"retrain_scale": RETRAIN_SCALE_NOTE},
}

AMOEBANET_PRESET_CATALOG = {
    "labels": PRESET_LABELS,
    "search": {
        "quick": {
            "warmup_epochs": 1,
            "population_size": 4,
            "num_cycles": 4,
            "tournament_size": 2,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "max_batches": 4,
            "valid_max_batches": 2,
            "device": "cpu",
        },
        "demo": {
            "warmup_epochs": 2,
            "population_size": 8,
            "num_cycles": 12,
            "tournament_size": 3,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "max_batches": 8,
            "valid_max_batches": 4,
            "device": "auto",
        },
        "paper": {
            "warmup_epochs": 25,
            "population_size": 50,
            "num_cycles": 100,
            "tournament_size": 5,
            "init_channels": 16,
            "layers": 8,
            "batch_size": 96,
            "max_batches": None,
            "valid_max_batches": None,
            "device": "auto",
        },
    },
    "retrain": RSPS_PRESET_CATALOG["retrain"],
    "search_hints": {
        "quick": "总 9 步(预热 1 + 种群 4 + 进化 4), 锦标赛 2, CPU 数分钟跑通 AmoebaNet",
        "demo": "总 22 步(预热 2 + 种群 8 + 进化 12), 锦标赛 3, 小网络 CPU 可接受",
        "paper": "总 175 步(预热 25 + 种群 50 + 进化 100), 锦标赛 5, GPU 推荐",
    },
    "retrain_hints": RSPS_PRESET_CATALOG["retrain_hints"],
    "notes": {"retrain_scale": RETRAIN_SCALE_NOTE},
}

MNASNET_PRESET_CATALOG = {
    "labels": PRESET_LABELS,
    "search": {
        "quick": {
            "warmup_epochs": 1,
            "controller_steps": 4,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "train_batches_per_step": 2,
            "params_penalty": 0.5,
            "flops_penalty": 0.5,
            "target_params_m": 1.0,
            "target_flops_m": 50.0,
            "max_batches": 4,
            "valid_max_batches": 2,
            "device": "cpu",
        },
        "demo": {
            "warmup_epochs": 2,
            "controller_steps": 12,
            "init_channels": 8,
            "layers": 4,
            "batch_size": 32,
            "train_batches_per_step": 4,
            "params_penalty": 0.5,
            "flops_penalty": 0.5,
            "target_params_m": 1.0,
            "target_flops_m": 50.0,
            "max_batches": 8,
            "valid_max_batches": 4,
            "device": "auto",
        },
        "paper": {
            "warmup_epochs": 25,
            "controller_steps": 100,
            "init_channels": 16,
            "layers": 8,
            "batch_size": 96,
            "train_batches_per_step": 8,
            "params_penalty": 0.5,
            "flops_penalty": 0.5,
            "target_params_m": 1.0,
            "target_flops_m": 50.0,
            "max_batches": None,
            "valid_max_batches": None,
            "device": "auto",
        },
    },
    "retrain": RSPS_PRESET_CATALOG["retrain"],
    "search_hints": {
        "quick": "总 5 步(预热 1 + 控制器 4), 多目标 RL, CPU 数分钟跑通 MnasNet",
        "demo": "总 14 步(预热 2 + 控制器 12), 精度-效率权衡, 小网络 CPU 可接受",
        "paper": "总 125 步(预热 25 + 控制器 100), 接近论文规模; GPU 推荐",
    },
    "retrain_hints": RSPS_PRESET_CATALOG["retrain_hints"],
    "notes": {"retrain_scale": RETRAIN_SCALE_NOTE},
}

_CODE_PRESET_CATALOGS = {
    "darts": DARTS_PRESET_CATALOG,
    "rsps": RSPS_PRESET_CATALOG,
    "snas": SNAS_PRESET_CATALOG,
    "re": RE_PRESET_CATALOG,
    "enas": ENAS_PRESET_CATALOG,
    "nasnet": NASNET_PRESET_CATALOG,
    "amoebanet": AMOEBANET_PRESET_CATALOG,
    "mnasnet": MNASNET_PRESET_CATALOG,
}

SNAS_SEARCH_MATCH_KEYS = [
    "epochs", "init_channels", "layers", "batch_size",
    "arch_learning_rate", "temperature", "max_batches",
]


def get_preset_catalog(algorithm):
    """返回算法预设目录; 无 presets 能力或未内置时返回 None"""
    if not algorithm:
        return None
    if not algorithm_has_feature(algorithm, "presets"):
        caps = get_effective_capabilities(algorithm)
        if not caps.get("presets"):
            return None
    code = getattr(algorithm, "code", None)
    return _CODE_PRESET_CATALOGS.get(code)


def _same_batch_limit(left, right):
    if left in (None, "") and right in (None, ""):
        return True
    try:
        return int(left) == int(right)
    except (TypeError, ValueError):
        return left == right


def _score_preset_match(params, preset_values, match_keys, heavy_keys=None):
    heavy_keys = heavy_keys or ()
    score = 0
    for key in match_keys:
        pv = preset_values.get(key)
        av = (params or {}).get(key)
        if key == "max_batches" or key == "valid_max_batches":
            if _same_batch_limit(av, pv):
                score += 2
        elif av == pv or (str(av).isdigit() and str(pv).isdigit() and int(av) == int(pv)):
            score += 3 if key in heavy_keys else 1
    return score


def infer_search_preset(algorithm, params):
    """
    根据搜索参数推断档位(quick/demo/paper), 供 baseline 对等与 UI 展示。
    无 preset_catalog 时返回 None。
    """
    catalog = get_preset_catalog(algorithm)
    if not catalog or not catalog.get("search"):
        return None
    caps = get_effective_capabilities(algorithm)
    code = getattr(algorithm, "code", None)
    if caps.get("search_steps") == "warmup_plus_samples":
        match_keys = [
            "warmup_epochs", "num_samples", "init_channels", "layers",
            "batch_size", "max_batches", "valid_max_batches",
        ]
        heavy_keys = ("warmup_epochs", "num_samples")
    elif caps.get("search_steps") == "warmup_population_cycles":
        match_keys = [
            "warmup_epochs", "population_size", "num_cycles", "init_channels", "layers",
            "batch_size", "max_batches", "valid_max_batches",
        ]
        heavy_keys = ("population_size", "num_cycles")
    elif caps.get("search_steps") == "warmup_plus_controller_steps":
        match_keys = [
            "warmup_epochs", "controller_steps", "init_channels", "layers",
            "batch_size", "train_batches_per_step", "max_batches", "valid_max_batches",
        ]
        heavy_keys = ("controller_steps",)
    elif caps.get("search_steps") == "num_episodes":
        match_keys = [
            "num_episodes", "train_epochs_per_episode", "init_channels", "layers",
            "batch_size", "max_batches", "valid_max_batches",
        ]
        heavy_keys = ("num_episodes",)
    elif code == "snas":
        match_keys = SNAS_SEARCH_MATCH_KEYS
        heavy_keys = ("epochs",)
    else:
        match_keys = ["epochs", "init_channels", "layers", "batch_size", "first_order", "max_batches"]
        heavy_keys = ("epochs",)

    best_name = "demo"
    best_score = -1
    for name, preset_values in catalog["search"].items():
        score = _score_preset_match(params, preset_values, match_keys, heavy_keys=heavy_keys)
        if score > best_score:
            best_score = score
            best_name = name
    return best_name
