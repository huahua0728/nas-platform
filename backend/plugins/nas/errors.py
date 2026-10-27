# -*- coding: utf-8 -*-
"""将训练/调度原始 traceback 映射为用户可读提示(中/英)"""
import re

_RULES_ZH = [
    (
        re.compile(r"CUDA out of memory|OutOfMemoryError", re.I),
        "GPU 显存不足。请减小 batch_size、init_channels 或 layers，或改用 CPU 设备。",
    ),
    (
        re.compile(r"No such file or directory.*dataset|FileNotFoundError", re.I),
        "数据集路径不存在。请在「数据集管理」检查 path，或留空以自动下载内置数据集(MNIST/CIFAR/SVHN 等)。",
    ),
    (
        re.compile(r"CUDA error|NVML|cuDNN", re.I),
        "CUDA 运行异常。请检查 GPU 驱动与 PyTorch CUDA 版本是否匹配，或改用 device=cpu。",
    ),
    (
        re.compile(r"prefork|WorkerLostError|SIGSEGV", re.I),
        "Celery Worker 进程异常退出。NAS 训练须使用 solo 池: "
        "celery -A application worker -l info --pool=solo --concurrency=1",
    ),
    (
        re.compile(r"does not implement kill_job|TaskPool", re.I),
        "任务调度配置不当。NAS 训练请使用 Celery solo 池并单并发: "
        "celery -A application worker -l info --pool=solo --concurrency=1",
    ),
    (
        re.compile(r"Connection refused.*6379|redis", re.I),
        "无法连接 Redis。若不需要 Celery，可关闭 Redis 走线程模式；否则请启动 Redis 并检查 REDIS_URL。",
    ),
    (
        re.compile(r"尚未实现", re.I),
        "所选算法尚未实现。请在 backend/plugins/nas/algorithms/ 注册并实现 run()。",
    ),
]

_RULES_EN = [
    (
        re.compile(r"CUDA out of memory|OutOfMemoryError", re.I),
        "GPU out of memory. Reduce batch_size, init_channels, or layers, or set device=cpu.",
    ),
    (
        re.compile(r"No such file or directory.*dataset|FileNotFoundError", re.I),
        "Dataset path not found. Check path in Dataset management, or leave empty for auto-download.",
    ),
    (
        re.compile(r"CUDA error|NVML|cuDNN", re.I),
        "CUDA runtime error. Check GPU driver / PyTorch CUDA build, or use device=cpu.",
    ),
    (
        re.compile(r"prefork|WorkerLostError|SIGSEGV", re.I),
        "Celery worker crashed. Use solo pool: celery -A application worker -l info --pool=solo --concurrency=1",
    ),
    (
        re.compile(r"Connection refused.*6379|redis", re.I),
        "Cannot connect to Redis. Start Redis and check REDIS_URL, or run without Celery (thread mode).",
    ),
    (
        re.compile(r"尚未实现|not implemented", re.I),
        "Algorithm runner not implemented. Register run() under backend/plugins/nas/algorithms/.",
    ),
]


def _apply_rules(text, rules, lang="zh"):
    for pattern, hint in rules:
        if pattern.search(text):
            snippet = text.strip().splitlines()[0][:240]
            if lang == "en":
                return f"{hint}\n\nOriginal: {snippet}"
            return f"{hint}\n\n原始信息: {snippet}"
    first_line = text.strip().splitlines()[0][:400]
    if len(text) < 600:
        return first_line
    suffix = "…(see task log download for full trace)" if lang == "en" else "…(完整错误见任务日志下载)"
    return f"{first_line}\n{suffix}"


def humanize_error_msg(raw, lang="zh"):
    """返回友好提示; lang: zh | en"""
    if not raw:
        return raw
    text = str(raw)
    lang = "en" if (lang or "zh").lower().startswith("en") else "zh"
    rules = _RULES_EN if lang == "en" else _RULES_ZH
    return _apply_rules(text, rules, lang=lang)
