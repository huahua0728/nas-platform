# -*- coding: utf-8 -*-
"""可选 TensorBoard 指标写入(任务 params/retrain_params 中 tensorboard=true)"""
import logging
import os

from django.conf import settings

logger = logging.getLogger(__name__)


class TensorBoardSink:
    """按 phase 写入 tensorboard 日志目录"""

    def __init__(self, task_id, phase="search", enabled=False):
        self.task_id = task_id
        self.phase = phase
        self.enabled = bool(enabled)
        self.log_dir = None
        self.writer = None
        if self.enabled:
            self._init_writer()

    def _init_writer(self):
        try:
            from torch.utils.tensorboard import SummaryWriter
        except ImportError:
            logger.info("tensorboard 未安装, 任务 #%s 跳过 TB 写入", self.task_id)
            self.enabled = False
            return
        root = os.path.join(settings.LOGS_FILE, "nas", "tensorboard", f"task_{self.task_id}", self.phase)
        os.makedirs(root, exist_ok=True)
        self.log_dir = root
        self.writer = SummaryWriter(log_dir=root)

    def write_epoch(self, epoch, metrics):
        if not self.enabled or not self.writer:
            return
        mapping = [
            ("train/loss", metrics.get("train_loss")),
            ("train/acc", metrics.get("train_acc")),
            ("val/loss", metrics.get("val_loss")),
            ("val/acc", metrics.get("val_acc")),
        ]
        extra = metrics.get("extra") or {}
        if extra.get("lr") is not None:
            mapping.append(("lr", extra["lr"]))
        for tag, value in mapping:
            if value is not None:
                try:
                    self.writer.add_scalar(tag, float(value), epoch)
                except (TypeError, ValueError):
                    pass

    def close(self):
        if self.writer:
            try:
                self.writer.close()
            except Exception:
                pass
            self.writer = None
