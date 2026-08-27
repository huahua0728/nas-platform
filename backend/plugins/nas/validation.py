# -*- coding: utf-8 -*-
"""
NAS算法平台-任务参数与兼容性校验
依据算法 params_schema 对提交参数做类型/范围/取值校验, 并校验算法-数据集兼容性。
校验在任务创建(序列化器)与提交执行(视图)两处调用, 保证前后端一致、防止绕过。
"""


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


def validate_compatibility(algorithm, dataset):
    """
    校验算法与数据集是否匹配, 返回错误信息(为空表示通过)。
    算法 supported_task_types 为空表示不限制; 否则数据集任务类型必须在其中。
    """
    supported = getattr(algorithm, "supported_task_types", None) or []
    if not supported:
        return ""
    if dataset.task_type not in supported:
        names = "/".join(supported)
        return f"算法[{algorithm.name}]仅支持任务类型为[{names}]的数据集, 当前数据集[{dataset.name}]为[{dataset.task_type}]"
    return ""
