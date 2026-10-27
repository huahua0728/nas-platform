# -*- coding: utf-8 -*-
"""数据集元信息: 数据来源类型(自动下载 / 需配置路径 / 需手动下载)"""

DATA_SOURCE_AUTO = "auto"
DATA_SOURCE_MANUAL_PATH = "manual_path"
DATA_SOURCE_MANUAL_DOWNLOAD = "manual_download"

DATA_SOURCE_LABELS = {
    DATA_SOURCE_AUTO: "自动下载",
    DATA_SOURCE_MANUAL_PATH: "需配置路径",
    DATA_SOURCE_MANUAL_DOWNLOAD: "需手动下载",
}

_IMAGENET_PATH_CODES = frozenset({"imagenet1k", "imagenet100", "imagenet10"})
_MANUAL_DOWNLOAD_CODES = frozenset({"imagenet16_120", "stanford_cars"})


def is_imagefolder_code(code):
    code = (code or "").strip()
    return code == "imagefolder" or code.startswith("imagefolder_")


def resolve_data_source_type(code):
    """根据 code 判定数据来源类型, 供 UI 标识与文档说明。"""
    code = (code or "").strip()
    if code in _IMAGENET_PATH_CODES or is_imagefolder_code(code):
        return DATA_SOURCE_MANUAL_PATH
    if code in _MANUAL_DOWNLOAD_CODES:
        return DATA_SOURCE_MANUAL_DOWNLOAD
    return DATA_SOURCE_AUTO


def resolve_data_source_label(code):
    return DATA_SOURCE_LABELS.get(resolve_data_source_type(code), DATA_SOURCE_LABELS[DATA_SOURCE_AUTO])
