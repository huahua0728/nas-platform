# -*- coding: utf-8 -*-
"""
NAS 算法能力声明: phases / features / presets
前端与视图据此决定重训、架构图、预设档位等是否展示, 避免硬编码 algorithm.code。
"""
DEFAULT_CAPABILITIES = {
    "phases": ["search"],
    "features": ["training_curves"],
    "presets": [],
    "result_type": "generic",
    "search_steps": "epochs",
    "search_steps_fields": ["epochs"],
    "baseline_peers": [],
}

# search_steps 模式 -> 默认步数字段(可被 capabilities.search_steps_fields 覆盖)
SEARCH_STEPS_MODES = {
    "epochs": {
        "fields": ["epochs"],
        "defaults": {"epochs": 0},
    },
    "warmup_plus_samples": {
        "fields": ["warmup_epochs", "num_samples"],
        "defaults": {"warmup_epochs": 2, "num_samples": 8},
    },
    "num_cycles": {
        "fields": ["num_cycles"],
        "defaults": {"num_cycles": 20},
    },
    "warmup_population_cycles": {
        "fields": ["warmup_epochs", "population_size", "num_cycles"],
        "defaults": {"warmup_epochs": 2, "population_size": 8, "num_cycles": 20},
    },
    "warmup_plus_controller_steps": {
        "fields": ["warmup_epochs", "controller_steps"],
        "defaults": {"warmup_epochs": 2, "controller_steps": 20},
    },
    "num_episodes": {
        "fields": ["num_episodes"],
        "defaults": {"num_episodes": 20},
    },
    "num_samples": {
        "fields": ["num_samples"],
        "defaults": {"num_samples": 20},
    },
    "warmup_plus_iterations": {
        "fields": ["warmup_epochs", "num_iterations"],
        "defaults": {"warmup_epochs": 2, "num_iterations": 30},
    },
    "warmup_plus_bo_iterations": {
        "fields": ["warmup_epochs", "num_iterations"],
        "defaults": {"warmup_epochs": 2, "num_iterations": 20},
    },
    "warmup_init_iterations": {
        "fields": ["warmup_epochs", "num_init", "num_iterations"],
        "defaults": {"warmup_epochs": 2, "num_init": 8, "num_iterations": 20},
    },
    "warmup_population_generations": {
        "fields": ["warmup_epochs", "population_size", "num_generations"],
        "defaults": {"warmup_epochs": 2, "population_size": 10, "num_generations": 20},
    },
}

# DARTS 完整能力(迁移回填与文档参考)
DARTS_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "metric_extra", "presets"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "epochs",
    "search_steps_fields": ["epochs"],
    "baseline_peers": ["rsps"],
}

# RSPS: 与 DARTS 共用 Genotype/重训/架构图; 搜索步数 = warmup_epochs + num_samples
RSPS_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_plus_samples",
    "search_steps_fields": ["warmup_epochs", "num_samples"],
    "baseline_peers": ["darts"],
}

# RE: 进度/详情总步数 = warmup_epochs + population_size + num_cycles
RE_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_population_cycles",
    "search_steps_fields": ["warmup_epochs", "population_size", "num_cycles"],
    "baseline_peers": ["rsps"],
}

# SNAS: 与 DARTS 共用 Genotype/重训/架构图; Concrete 随机可微搜索
SNAS_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "metric_extra"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "epochs",
    "search_steps_fields": ["epochs"],
    "baseline_peers": ["darts"],
}

# ENAS: Google RL + 权重共享; 总步数 = warmup_epochs + controller_steps
ENAS_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_plus_controller_steps",
    "search_steps_fields": ["warmup_epochs", "controller_steps"],
    "baseline_peers": ["nasnet"],
}

# NASNet: Google RL; 总步数 = num_episodes
NASNET_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "num_episodes",
    "search_steps_fields": ["num_episodes"],
    "baseline_peers": ["enas"],
}

# AmoebaNet: Google 锦标赛 Regularized Evolution; 总步数同 RE
AMOEBANET_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_population_cycles",
    "search_steps_fields": ["warmup_epochs", "population_size", "num_cycles"],
    "baseline_peers": ["re"],
}

# MnasNet: Google 多目标 RL; 总步数 = warmup_epochs + controller_steps
MNASNET_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_plus_controller_steps",
    "search_steps_fields": ["warmup_epochs", "controller_steps"],
    "baseline_peers": ["enas"],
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

LOCAL_SEARCH_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_plus_iterations",
    "search_steps_fields": ["warmup_epochs", "num_iterations"],
    "baseline_peers": ["random_search"],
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

NSGA2_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics", "pareto_front"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_population_generations",
    "search_steps_fields": ["warmup_epochs", "population_size", "num_generations"],
    "baseline_peers": ["genetic_algorithm"],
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

# GP-BO: 高斯过程代理 + EI 采集; 总步数 = warmup_epochs + num_iterations
GP_BO_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_plus_bo_iterations",
    "search_steps_fields": ["warmup_epochs", "num_iterations"],
    "baseline_peers": ["random_search"],
}

# BANANAS: 神经预测器集成 + 变异采集优化; 总步数 = warmup_epochs + num_init + num_iterations
BANANAS_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_init_iterations",
    "search_steps_fields": ["warmup_epochs", "num_init", "num_iterations"],
    "baseline_peers": ["npenas"],
}

# NPENAS: 预测器引导进化; 总步数 = warmup_epochs + population_size + num_generations
NPENAS_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "warmup_population_cycles",
    "search_steps_fields": ["warmup_epochs", "population_size", "num_generations"],
    "baseline_peers": ["bananas"],
}

# 零成本代理(SynFlow/NASWOT/SNIP/GraSP): 无需训练, 总步数 = num_samples;
# 代理分数非精度, 不与精度类算法做 baseline 对比
ZERO_COST_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "presets", "sample_metrics"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
    "search_steps": "num_samples",
    "search_steps_fields": ["num_samples"],
    "baseline_peers": [],
}

_CODE_CAPABILITY_TEMPLATES = {
    "darts": DARTS_CAPABILITIES,
    "rsps": RSPS_CAPABILITIES,
    "re": RE_CAPABILITIES,
    "snas": SNAS_CAPABILITIES,
    "enas": ENAS_CAPABILITIES,
    "nasnet": NASNET_CAPABILITIES,
    "amoebanet": AMOEBANET_CAPABILITIES,
    "mnasnet": MNASNET_CAPABILITIES,
    "random_search": RANDOM_SEARCH_CAPABILITIES,
    "local_search": LOCAL_SEARCH_CAPABILITIES,
    "genetic_algorithm": GA_CAPABILITIES,
    "nsga2": NSGA2_CAPABILITIES,
    "moead": MOEAD_CAPABILITIES,
    "gp_bo": GP_BO_CAPABILITIES,
    "bananas": BANANAS_CAPABILITIES,
    "npenas": NPENAS_CAPABILITIES,
    "synflow": ZERO_COST_CAPABILITIES,
    "naswot": ZERO_COST_CAPABILITIES,
    "snip": ZERO_COST_CAPABILITIES,
    "grasp": ZERO_COST_CAPABILITIES,
}


def normalize_capabilities(raw):
    """合并默认值, 保证 phases/features 为列表"""
    base = dict(DEFAULT_CAPABILITIES)
    if isinstance(raw, dict):
        base.update(raw)
    phases = base.get("phases") or ["search"]
    features = base.get("features") or ["training_curves"]
    presets = base.get("presets") or []
    search_steps = base.get("search_steps") or "epochs"
    search_steps_fields = base.get("search_steps_fields")
    if not search_steps_fields:
        mode_cfg = SEARCH_STEPS_MODES.get(search_steps) or SEARCH_STEPS_MODES["epochs"]
        search_steps_fields = mode_cfg["fields"]
    baseline_peers = base.get("baseline_peers") or []
    return {
        "phases": list(phases),
        "features": list(features),
        "presets": list(presets),
        "result_type": base.get("result_type") or "generic",
        "search_steps": search_steps,
        "search_steps_fields": list(search_steps_fields),
        "baseline_peers": list(baseline_peers),
    }


def _merge_code_template(caps, code, raw=None):
    """DB 已部分配置 capabilities 时, 用内置模板补全 search_steps / features 等字段"""
    template = _CODE_CAPABILITY_TEMPLATES.get(code)
    if not template:
        return caps
    raw = raw if isinstance(raw, dict) else {}
    merged = dict(caps)
    for key, val in template.items():
        if key not in raw or raw.get(key) in (None, [], ""):
            merged[key] = val
        elif key == "features" and isinstance(raw.get("features"), list):
            features = list(merged.get("features") or [])
            for feat in template.get("features") or []:
                if feat not in features:
                    features.append(feat)
            merged["features"] = features
    return merged


def _capabilities_configured(raw):
    if not isinstance(raw, dict) or not raw:
        return False
    return bool(raw.get("phases") or raw.get("features") or raw.get("presets") or raw.get("result_type"))


def get_effective_capabilities(algorithm):
    """
    解析算法有效能力: DB 已配置则用 DB; 否则 darts 用内置模板; 其余从 runner 模块推断。
    科研人员接入新算法时无需在「算法管理」手工填写 capabilities。
    """
    code = getattr(algorithm, "code", None) if algorithm else None
    raw = getattr(algorithm, "capabilities", None) if algorithm else None
    if _capabilities_configured(raw):
        return _merge_code_template(normalize_capabilities(raw), code, raw)

    if code == "darts":
        return normalize_capabilities(DARTS_CAPABILITIES)
    if code == "rsps":
        return normalize_capabilities(RSPS_CAPABILITIES)
    if code == "re":
        return normalize_capabilities(RE_CAPABILITIES)
    if code == "enas":
        return normalize_capabilities(ENAS_CAPABILITIES)
    if code == "nasnet":
        return normalize_capabilities(NASNET_CAPABILITIES)
    if code == "amoebanet":
        return normalize_capabilities(AMOEBANET_CAPABILITIES)
    if code == "mnasnet":
        return normalize_capabilities(MNASNET_CAPABILITIES)
    if code == "random_search":
        return normalize_capabilities(RANDOM_SEARCH_CAPABILITIES)
    if code == "local_search":
        return normalize_capabilities(LOCAL_SEARCH_CAPABILITIES)
    if code == "genetic_algorithm":
        return normalize_capabilities(GA_CAPABILITIES)
    if code == "nsga2":
        return normalize_capabilities(NSGA2_CAPABILITIES)
    if code == "moead":
        return normalize_capabilities(MOEAD_CAPABILITIES)

    template = _CODE_CAPABILITY_TEMPLATES.get(code)
    if template:
        return normalize_capabilities(template)

    phases = ["search"]
    features = ["training_curves"]
    if algorithm:
        from nas.algorithms.registry import load_runner_module

        module = load_runner_module(algorithm)
        if module:
            if hasattr(module, "run_retrain"):
                phases.append("retrain")
            if hasattr(module, "render_artifacts"):
                features.append("arch_viz")

    return normalize_capabilities({"phases": phases, "features": features, "result_type": "generic"})


def algorithm_supports_phase(algorithm, phase):
    caps = get_effective_capabilities(algorithm)
    return phase in caps["phases"]


def algorithm_has_feature(algorithm, feature):
    caps = get_effective_capabilities(algorithm)
    return feature in caps["features"]


def resolve_baseline_peer_code(algorithm):
    """从 capabilities.baseline_peers 解析 baseline 对比对端算法 code(取首个)"""
    caps = get_effective_capabilities(algorithm)
    peers = caps.get("baseline_peers") or []
    if not peers:
        return None
    return peers[0]


def _resolve_step_field_value(params, algorithm, key, fallback=0):
    """从任务参数 / 算法 default_params / 模式默认值 解析整型步数字段"""
    params = params or {}
    val = params.get(key)
    if val in (None, ""):
        if algorithm is not None:
            db_defaults = getattr(algorithm, "default_params", None) or {}
            if isinstance(db_defaults, dict) and db_defaults.get(key) not in (None, ""):
                val = db_defaults[key]
    if val in (None, ""):
        val = fallback
    try:
        return int(val)
    except (TypeError, ValueError):
        return int(fallback or 0)


def resolve_search_total_steps(algorithm, params):
    """
    从 capabilities.search_steps + search_steps_fields 解析搜索阶段总步数(进度条用)。
    各字段求和; 缺省值来自算法 default_params 或 SEARCH_STEPS_MODES 默认值。
    """
    caps = get_effective_capabilities(algorithm)
    params = params or {}
    mode = caps.get("search_steps") or "epochs"
    fields = caps.get("search_steps_fields") or []
    if not fields:
        mode_cfg = SEARCH_STEPS_MODES.get(mode) or SEARCH_STEPS_MODES["epochs"]
        fields = mode_cfg["fields"]
    defaults = (SEARCH_STEPS_MODES.get(mode) or {}).get("defaults") or {}
    return sum(
        _resolve_step_field_value(params, algorithm, key, defaults.get(key, 0))
        for key in fields
    )


def has_search_result(result):
    """任务是否已有可进入重训/展示的搜索结果"""
    if not result:
        return False
    if getattr(result, "genotype", None):
        return True
    payload = getattr(result, "result_payload", None)
    if payload:
        return True
    summary = getattr(result, "result_summary", None)
    if summary:
        return True
    return False
