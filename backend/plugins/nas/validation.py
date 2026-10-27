# -*- coding: utf-8 -*-
"""
NAS算法平台-任务参数与兼容性校验
依据算法 params_schema 对提交参数做类型/范围/取值校验, 并校验算法-数据集兼容性。
校验在任务创建(序列化器)与提交执行(视图)两处调用, 保证前后端一致、防止绕过。
"""
import os


def _to_number(value):
    """尝试把参数值转成数值, 失败返回 None(布尔值不视为数值)"""
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return value
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def validate_params(params_schema, params):
    """
    依据 params_schema 校验 params, 返回错误信息列表(为空表示通过)。
    规则:
    - number: 必须是数值, 且落在 [min, max] 区间(若schema声明)
    - boolean: 必须是布尔值
    - select: 必须属于 options 枚举
    - 其他类型不做强制校验
    """
    errors = []
    schema = params_schema or {}
    params = params or {}

    for key, rule in schema.items():
        if not isinstance(rule, dict):
            continue
        # 未提交的参数交由默认值补全逻辑处理, 这里不校验
        if key not in params or params[key] is None or params[key] == "":
            continue
        value = params[key]
        label = rule.get("label") or key
        ptype = rule.get("type")

        if ptype == "number":
            num = _to_number(value)
            if num is None:
                errors.append(f"参数[{label}]必须是数值")
                continue
            lo, hi = rule.get("min"), rule.get("max")
            if lo is not None and num < lo:
                errors.append(f"参数[{label}]不能小于{lo}")
            if hi is not None and num > hi:
                errors.append(f"参数[{label}]不能大于{hi}")
        elif ptype == "boolean":
            if not isinstance(value, bool):
                errors.append(f"参数[{label}]必须是布尔值")
        elif ptype == "select":
            options = rule.get("options") or []
            if options and value not in options:
                errors.append(f"参数[{label}]取值必须是 {'/'.join(map(str, options))} 之一")

    return errors


def _is_imagefolder_dataset(dataset):
    code = (getattr(dataset, "code", None) or "").strip()
    return code == "imagefolder" or code.startswith("imagefolder_")


def _is_imagenet_dataset(dataset):
    code = (getattr(dataset, "code", None) or "").strip()
    return code in ("imagenet1k", "imagenet100", "imagenet10")


def _validate_train_layout(train_dir, *, kind_label):
    if not os.path.isdir(train_dir):
        return f"{kind_label} 缺少 train/ 子目录: {train_dir}"
    try:
        entries = os.listdir(train_dir)
    except OSError as exc:
        return f"无法读取 {kind_label} train/ 目录: {exc}"
    class_dirs = [name for name in entries if os.path.isdir(os.path.join(train_dir, name))]
    if not class_dirs:
        return f"{kind_label} train/ 下未发现类别子目录: {train_dir}"
    return ""


def _validate_eval_split(root, *, kind_label):
    for split in ("val", "valid", "test"):
        if os.path.isdir(os.path.join(root, split)):
            return ""
    return f"{kind_label} 缺少 val/ 或 test/ 子目录: {root}"


def validate_dataset_ready(dataset):
    """
    校验数据集是否可用于训练。
    ImageFolder / ImageNet 类数据集必须配置有效 path 且含 train/ 子目录。
    返回错误信息字符串; 为空表示通过。
    """
    if not dataset:
        return ""
    is_imagefolder = _is_imagefolder_dataset(dataset)
    is_imagenet = _is_imagenet_dataset(dataset)
    if not is_imagefolder and not is_imagenet:
        return ""
    root = (getattr(dataset, "path", None) or "").strip()
    kind_label = "ImageNet" if is_imagenet else "ImageFolder"
    ds_name = getattr(dataset, "name", dataset.code)
    if not root:
        return f"数据集[{ds_name}]为 {kind_label} 格式, 必须配置数据路径"
    if not os.path.isdir(root):
        return f"数据集路径不存在: {root}"
    train_err = _validate_train_layout(os.path.join(root, "train"), kind_label=kind_label)
    if train_err:
        return train_err
    if is_imagenet:
        return _validate_eval_split(root, kind_label=kind_label)
    return ""


def validate_compatibility(algorithm, dataset):
    """
    算法与数据集兼容性校验: 数据集 task_type 须在算法 supported_task_types 内。
    supported_task_types 为空表示不限制。
    """
    if not algorithm or not dataset:
        return ""
    supported = getattr(algorithm, "supported_task_types", None) or []
    if not supported:
        return ""
    task_type = getattr(dataset, "task_type", None)
    if not task_type:
        return ""
    if task_type in supported:
        return ""
    algo_name = getattr(algorithm, "name", None) or getattr(algorithm, "code", "算法")
    ds_name = getattr(dataset, "name", None) or getattr(dataset, "code", "数据集")
    supported_text = ", ".join(str(item) for item in supported)
    return (
        f"算法[{algo_name}]不支持数据集[{ds_name}]的任务类型「{task_type}」"
        f"(支持: {supported_text})"
    )


RETRAIN_ALIGN_KEYS = ("init_channels", "layers")


def validate_retrain_alignment(search_params, retrain_params):
    """
    重训网络规模校验:
    - 允许重训侧 init_channels/layers 大于等于搜索侧(paper 档放大评估属正常设计)
    - 仅当任一项小于搜索期时拒绝, 避免误配更小网络导致评估无效
    返回错误信息列表; 为空表示通过。
    """
    search_params = search_params or {}
    retrain_params = retrain_params or {}
    errors = []
    labels = {"init_channels": "初始通道数", "layers": "网络层数"}
    for key in RETRAIN_ALIGN_KEYS:
        sv = search_params.get(key)
        rv = retrain_params.get(key)
        if sv is None or sv == "" or rv is None or rv == "":
            continue
        if int(rv) < int(sv):
            label = labels.get(key, key)
            errors.append(
                f"重训参数[{label}]={rv} 小于搜索参数[{label}]={sv}, "
                f"派生架构按搜索规模构建, 重训规模不应缩小"
            )
    return errors


def inherit_retrain_from_search(search_params, retrain_params):
    """将搜索期的 init_channels/layers 写入重训参数(未显式提交时)"""
    merged = dict(retrain_params or {})
    search_params = search_params or {}
    for key in RETRAIN_ALIGN_KEYS:
        if search_params.get(key) not in (None, "") and merged.get(key) in (None, ""):
            merged[key] = search_params[key]
    return merged


def resolve_search_total_epochs(algorithm, params):
    """根据算法 capabilities 从搜索参数解析总步数(用于进度条与 NasTask.total_epochs)"""
    from nas.algorithms.capabilities import resolve_search_total_steps

    return resolve_search_total_steps(algorithm, params)


def resolve_phase_total_epochs(task):
    """任务当前阶段的总步数(列表/详情进度展示)"""
    if getattr(task, "current_phase", None) == "retrain":
        return int((task.retrain_params or {}).get("epochs") or task.total_epochs or 0)
    computed = resolve_search_total_epochs(getattr(task, "algorithm", None), task.params or {})
    return computed or int(task.total_epochs or 0)
