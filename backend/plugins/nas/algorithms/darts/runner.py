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
from nas.services import close_task_logger, setup_task_logger

from .genotypes import genotype_to_dict
from .train import TaskCancelled, run_search
from .visualize import render_task_arch_image

logger = logging.getLogger(__name__)


class TaskCallbacks:
    """训练循环回调: 每轮写NasMetric并更新任务进度; 每轮检查任务是否被取消; 每轮写任务日志"""

    def __init__(self, task_id, total_epochs, task_logger=None):
        self.task_id = task_id
        self.total_epochs = total_epochs
        self.task_logger = task_logger

    def log(self, msg, *args):
        """写任务日志文件(供前端实时查看), 未配置logger时静默"""
        if self.task_logger:
            self.task_logger.info(msg, *args)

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
        NasTask.objects.filter(id=self.task_id).update(
            current_epoch=epoch, progress=min(progress, 99.9), last_heartbeat_time=timezone.now()
        )
        extra = metrics.get("extra") or {}
        self.log(
            "epoch %s/%s | train_loss %s | train_acc %s%% | val_loss %s | val_acc %s%% | lr %s | 耗时 %ss",
            epoch, self.total_epochs, metrics.get("train_loss"), metrics.get("train_acc"),
            metrics.get("val_loss"), metrics.get("val_acc"), extra.get("lr"), extra.get("epoch_time_s"),
        )

    def is_cancelled(self):
        close_old_connections()
        # 更新心跳并检查状态: 状态被改为cancelled(或任务被删除)即视为取消
        # 一次update同时完成心跳上报与存活判断, 无额外查询开销
        updated = NasTask.objects.filter(id=self.task_id, status="running").update(
            last_heartbeat_time=timezone.now()
        )
        return updated == 0


def run(task_id):
    """DARTS任务执行入口(后台线程/Celery中调用)"""
    close_old_connections()
    try:
        task = NasTask.objects.select_related("algorithm", "dataset").get(id=task_id)
    except NasTask.DoesNotExist:
        return

    # 建立任务独立日志文件并回写路径, 供前端实时查看训练过程
    task_logger, log_path = setup_task_logger(task_id)
    NasTask.objects.filter(id=task_id).update(log_path=log_path)

    try:
        NasTask.objects.filter(id=task_id).update(
            status="running", started_time=timezone.now(), last_heartbeat_time=timezone.now(),
            progress=0, error_msg=None,
        )
        total_epochs = task.total_epochs or int(task.params.get("epochs", 1))
        task_logger.info(
            "========== 任务开始 | 算法:%s | 数据集:%s | 总轮次:%s ==========",
            task.algorithm.name, task.dataset.name, total_epochs,
        )
        task_logger.info("任务参数: %s", task.params)
        callbacks = TaskCallbacks(task_id, total_epochs, task_logger=task_logger)
        result = run_search(task, task.params, callbacks)

        genotype = result["genotype"]
        genotype_dict = genotype_to_dict(genotype)
        # 生成架构可视化图: 失败不影响任务结果, 仅记录警告
        arch_image = None
        try:
            arch_image = render_task_arch_image(task_id, genotype_dict)
            task_logger.info("架构图已生成: media/%s", arch_image)
        except Exception as e:
            task_logger.warning("架构图生成失败(不影响任务结果): %s", e)
        NasResult.objects.update_or_create(
            task_id=task_id,
            defaults={
                "genotype": genotype_dict,
                "genotype_text": str(genotype),
                "best_acc": result["best_acc"],
                "best_epoch": result["best_epoch"],
                "params_m": result["params_m"],
                "arch_image": arch_image,
            },
        )
        NasTask.objects.filter(id=task_id).update(
            status="success", progress=100, finished_time=timezone.now()
        )
        task_logger.info(
            "========== 搜索完成 | 最优准确率:%s%% | 最优轮次:%s | 参数量:%sM ==========",
            result["best_acc"], result["best_epoch"], result["params_m"],
        )
        task_logger.info("最终架构 genotype: %s", genotype)
        logger.info("NAS task %s success, best_acc=%s", task_id, result["best_acc"])
    except TaskCancelled:
        NasTask.objects.filter(id=task_id).update(status="cancelled", finished_time=timezone.now())
        task_logger.info("========== 任务已被取消 ==========")
        logger.info("NAS task %s cancelled", task_id)
    except Exception as e:
        logger.exception("NAS task %s failed", task_id)
        task_logger.error("任务执行失败: %s", e)
        task_logger.error(traceback.format_exc())
        NasTask.objects.filter(id=task_id).update(
            status="failed",
            error_msg=f"{e}\n{traceback.format_exc()}"[:2000],
            finished_time=timezone.now(),
        )
    finally:
        close_task_logger(task_id)
        close_old_connections()
