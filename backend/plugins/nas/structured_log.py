# -*- coding: utf-8 -*-
"""NAS 结构化日志(JSON Lines), 便于 ELK/Loki 采集"""
import json
import logging

from django.conf import settings


def log_event(task_logger, event, phase="search", **fields):
    """写入一条结构化事件; NAS_STRUCTURED_LOGS=false 时降级为普通文本"""
    payload = {"event": event, "phase": phase, **fields}
    if getattr(settings, "NAS_STRUCTURED_LOGS", False):
        task_logger.info(json.dumps(payload, ensure_ascii=False))
    else:
        extras = " ".join(f"{k}={v}" for k, v in fields.items())
        task_logger.info("[%s] %s %s", event, phase, extras)


class NasJsonFormatter(logging.Formatter):
    """可选: 将 NAS 任务 logger 全量输出为 JSON"""

    def format(self, record):
        if isinstance(record.msg, dict):
            record.msg = json.dumps(record.msg, ensure_ascii=False)
        elif getattr(settings, "NAS_STRUCTURED_LOGS", False) and record.msg:
            payload = {
                "level": record.levelname,
                "logger": record.name,
                "message": record.getMessage(),
            }
            return json.dumps(payload, ensure_ascii=False)
        return super().format(record)
