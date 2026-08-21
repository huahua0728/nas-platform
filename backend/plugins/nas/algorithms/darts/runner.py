# -*- coding: utf-8 -*-
"""
DARTS算法运行器: 统一入口 run(task_id)
负责 从DB读任务参数 -> 执行搜索训练 -> 每轮回写指标 -> 结束回写结果
所有DB操作前先 close_old_connections, 保证子线程数据库连接可用
"""
import logging
import traceback

from django.db import close_old_connections
from django.utils import timezone

from nas.models import NasMetric, NasResult, NasTask

from .genotypes import genotype_to_dict
from .train import TaskCancelled, run_search

logger = logging.getLogger(__name__)


class TaskCallbacks:
    """训练循环回调: 每轮写NasMetric并更新任务进度; 每轮检查任务是否被取消"""

    def __init__(self, task_id, total_epochs):
        self.task_id = task_id
        self.total_epochs = total_epochs

    def on_epoch(self, epoch, metrics):
        close_old_connections()
        NasMetric.objects.update_or_create(
            task_id=self.task_id,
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
        NasTask.objects.filter(id=self.task_id).update(current_epoch=epoch, progress=min(progress, 99.9))

    def is_cancelled(self):
        close_old_connections()
        # 状态被改为cancelled(或任务被删除)即视为取消
        return not NasTask.objects.filter(id=self.task_id, status="running").exists()


def run(task_id):
    """DARTS任务执行入口(后台线程/Celery中调用)"""
    close_old_connections()
    try:
        task = NasTask.objects.select_related("algorithm", "dataset").get(id=task_id)
    except NasTask.DoesNotExist:
        return

    try:
        NasTask.objects.filter(id=task_id).update(
            status="running", started_time=timezone.now(), progress=0, error_msg=None
        )
        total_epochs = task.total_epochs or int(task.params.get("epochs", 1))
        callbacks = TaskCallbacks(task_id, total_epochs)
        result = run_search(task, task.params, callbacks)

        genotype = result["genotype"]
        NasResult.objects.update_or_create(
            task_id=task_id,
            defaults={
                "genotype": genotype_to_dict(genotype),
                "genotype_text": str(genotype),
                "best_acc": result["best_acc"],
                "best_epoch": result["best_epoch"],
                "params_m": result["params_m"],
            },
        )
        NasTask.objects.filter(id=task_id).update(
            status="success", progress=100, finished_time=timezone.now()
        )
        logger.info("NAS task %s success, best_acc=%s", task_id, result["best_acc"])
    except TaskCancelled:
        NasTask.objects.filter(id=task_id).update(status="cancelled", finished_time=timezone.now())
        logger.info("NAS task %s cancelled", task_id)
    except Exception as e:
        logger.exception("NAS task %s failed", task_id)
        NasTask.objects.filter(id=task_id).update(
            status="failed",
            error_msg=f"{e}\n{traceback.format_exc()}"[:2000],
            finished_time=timezone.now(),
        )
    finally:
        close_old_connections()
