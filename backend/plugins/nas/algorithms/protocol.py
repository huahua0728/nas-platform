# -*- coding: utf-8 -*-
"""
NAS 算法 Runner 契约(所有算法应遵循)

必需:
  - run(task_id): 搜索/主训练阶段
  - 训练循环中使用 TaskCallbacks.on_epoch / is_cancelled

可选:
  - run_retrain(task_id): 重训阶段(须在 capabilities.phases 中声明 retrain)
  - render_artifacts(task_id, result) -> dict: 架构图等可视化产物

TaskCallbacks 由平台提供, 算法 runner 实例化后传入训练函数。
"""
import threading

from django.db import close_old_connections
from django.utils import timezone

from nas.models import NasMetric, NasTask
from nas.structured_log import log_event
from nas.tensorboard_sink import TensorBoardSink


class TaskCancelled(Exception):
    """任务被用户取消时抛出"""


class TaskCallbacks:
    """训练循环回调: 每轮写 NasMetric、更新进度; 支持取消检测与心跳"""

    CANCEL_POLL_SEC = 2.0

    def __init__(self, task_id, total_epochs, task_logger=None, phase="search", params=None):
        self.task_id = task_id
        self.total_epochs = total_epochs
        self.task_logger = task_logger
        self.phase = phase
        self._params = params
        self._cancel_cache = False
        self._last_cancel_check = 0.0
        self._tb_sink = None
        self._tb_checked = False
        self._keepalive_stop = None
        self._keepalive_thread = None

    def log(self, msg, *args):
        if self.task_logger:
            self.task_logger.info(msg, *args)

    def _resolve_params(self):
        if self._params is not None:
            return self._params
        task = NasTask.objects.filter(id=self.task_id).values("params", "retrain_params").first()
        if not task:
            return {}
        return task["retrain_params"] if self.phase == "retrain" else (task["params"] or {})

    def _ensure_tensorboard(self):
        if self._tb_checked:
            return
        self._tb_checked = True
        params = self._resolve_params()
        enabled = bool(params.get("tensorboard"))
        self._tb_sink = TensorBoardSink(self.task_id, phase=self.phase, enabled=enabled)
        if enabled and self._tb_sink.log_dir and self.task_logger:
            self.log("TensorBoard 日志目录: %s", self._tb_sink.log_dir)

    def close(self):
        self._stop_keepalive()
        if self._tb_sink:
            self._tb_sink.close()

    def _start_keepalive(self, interval_sec=60):
        if self._keepalive_thread and self._keepalive_thread.is_alive():
            return
        self._stop_keepalive()
        self._keepalive_stop = threading.Event()

        def _loop():
            while not self._keepalive_stop.wait(interval_sec):
                if self._cancel_cache:
                    break
                try:
                    self.heartbeat()
                except Exception:
                    pass

        self._keepalive_thread = threading.Thread(target=_loop, name=f"nas-hb-{self.task_id}", daemon=True)
        self._keepalive_thread.start()

    def _stop_keepalive(self):
        if self._keepalive_stop:
            self._keepalive_stop.set()
        if self._keepalive_thread:
            self._keepalive_thread.join(timeout=2)
        self._keepalive_stop = None
        self._keepalive_thread = None

    def on_epoch(self, epoch, metrics):
        close_old_connections()
        self._ensure_tensorboard()
        if self._tb_sink:
            self._tb_sink.write_epoch(epoch, metrics)
        NasMetric.objects.update_or_create(
            task_id=self.task_id,
            phase=self.phase,
            epoch=epoch,
            defaults={
                "train_loss": metrics.get("train_loss"),
                "train_acc": metrics.get("train_acc"),
                "val_loss": metrics.get("val_loss"),
                "val_acc": metrics.get("val_acc"),
                "extra": metrics.get("extra"),
            },
        )
        progress = round(epoch / self.total_epochs * 100, 1) if self.total_epochs else 100
        NasTask.objects.filter(id=self.task_id).update(
            current_epoch=epoch, progress=min(progress, 99.9), last_heartbeat_time=timezone.now()
        )
        extra = metrics.get("extra") or {}
        self.log(
            "epoch %s/%s | train_loss %s | train_acc %s%% | val_loss %s | val_acc %s%% | lr %s | 耗时 %ss",
            epoch, self.total_epochs, metrics.get("train_loss"), metrics.get("train_acc"),
            metrics.get("val_loss"), metrics.get("val_acc"), extra.get("lr"), extra.get("epoch_time_s"),
        )
        if self.task_logger:
            log_event(
                self.task_logger, "epoch_end", phase=self.phase, task_id=self.task_id, epoch=epoch,
                train_loss=metrics.get("train_loss"), train_acc=metrics.get("train_acc"),
                val_loss=metrics.get("val_loss"), val_acc=metrics.get("val_acc"),
            )

    def on_epoch_start(self, epoch):
        close_old_connections()
        self._start_keepalive()
        NasTask.objects.filter(id=self.task_id, status="running").update(
            current_epoch=epoch, last_heartbeat_time=timezone.now()
        )
        self.log("开始 epoch %s/%s", epoch, self.total_epochs)

    def heartbeat(self, msg=None):
        close_old_connections()
        NasTask.objects.filter(id=self.task_id, status="running").update(
            last_heartbeat_time=timezone.now()
        )
        if msg:
            self.log(msg)

    def is_cancelled(self):
        import time

        now = time.monotonic()
        if now - self._last_cancel_check < self.CANCEL_POLL_SEC:
            return self._cancel_cache
        close_old_connections()
        status = NasTask.objects.filter(id=self.task_id).values_list("status", flat=True).first()
        self._cancel_cache = status != "running"
        self._last_cancel_check = now
        return self._cancel_cache
