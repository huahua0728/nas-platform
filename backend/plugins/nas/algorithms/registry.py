# -*- coding: utf-8 -*-
"""
算法运行模块解析: 优先读 NasAlgorithm.entry, ALGORITHM_MODULES / entry_points 作 fallback
"""
import importlib
import logging

logger = logging.getLogger(__name__)

# 开发期快捷注册(可选); 生产以 DB entry 为准
ALGORITHM_MODULES = {
    "darts": "nas.algorithms.darts.runner",
    "pcdarts": "nas.algorithms.pcdarts.runner",
    "drnas": "nas.algorithms.drnas.runner",
    "rsps": "nas.algorithms.rsps.runner",
    "re": "nas.algorithms.re.runner",
    "snas": "nas.algorithms.snas.runner",
    "enas": "nas.algorithms.enas.runner",
    "nasnet": "nas.algorithms.nasnet.runner",
    "amoebanet": "nas.algorithms.amoebanet.runner",
    "mnasnet": "nas.algorithms.mnasnet.runner",
    "random_search": "nas.algorithms.random_search.runner",
    "local_search": "nas.algorithms.local_search.runner",
    "genetic_algorithm": "nas.algorithms.genetic_algorithm.runner",
    "nsga2": "nas.algorithms.nsga2.runner",
    "moead": "nas.algorithms.moead.runner",
    "gp_bo": "nas.algorithms.gp_bo.runner",
    "bananas": "nas.algorithms.bananas.runner",
    "npenas": "nas.algorithms.npenas.runner",
    "synflow": "nas.algorithms.synflow.runner",
    "naswot": "nas.algorithms.naswot.runner",
    "snip": "nas.algorithms.snip.runner",
    "grasp": "nas.algorithms.grasp.runner",
}

# setuptools entry_points 组名: nas.algorithms
ENTRY_POINT_GROUP = "nas.algorithms"
_ENTRY_POINT_CACHE = None


def _load_entry_point_modules():
    """从 pip 安装的插件包加载算法 runner 映射(code -> module_path)"""
    global _ENTRY_POINT_CACHE
    if _ENTRY_POINT_CACHE is not None:
        return _ENTRY_POINT_CACHE
    mapping = {}
    try:
        try:
            from importlib.metadata import entry_points
        except ImportError:
            from importlib_metadata import entry_points  # noqa: F401

        eps = entry_points()
        if hasattr(eps, "select"):
            items = eps.select(group=ENTRY_POINT_GROUP)
        else:
            items = eps.get(ENTRY_POINT_GROUP, [])
        for ep in items:
            code = ep.name
            try:
                mapping[code] = ep.value if hasattr(ep, "value") else ep.module
            except Exception:
                logger.exception("解析 entry_point [%s] 失败", code)
    except Exception:
        logger.debug("未加载 entry_points 组 %s", ENTRY_POINT_GROUP, exc_info=True)
    _ENTRY_POINT_CACHE = mapping
    return mapping


def list_registered_algorithms():
    """列出内置 + entry_point 已注册算法 code"""
    codes = set(ALGORITHM_MODULES.keys())
    codes.update(_load_entry_point_modules().keys())
    return sorted(codes)


def resolve_runner_module(algorithm):
    """
    解析算法 runner 模块路径。
    顺序: algorithm.entry > ALGORITHM_MODULES[code] > entry_points[code]
    """
    if not algorithm:
        return None
    entry = (getattr(algorithm, "entry", None) or "").strip()
    if entry:
        return entry
    code = getattr(algorithm, "code", None)
    if code in ALGORITHM_MODULES:
        return ALGORITHM_MODULES[code]
    return _load_entry_point_modules().get(code)


def load_runner_module(algorithm):
    """导入并返回 runner 模块; 失败返回 None"""
    module_path = resolve_runner_module(algorithm)
    if not module_path:
        return None
    try:
        return importlib.import_module(module_path)
    except Exception:
        logger.exception("无法加载算法模块 %s (code=%s)", module_path, getattr(algorithm, "code", "?"))
        return None
