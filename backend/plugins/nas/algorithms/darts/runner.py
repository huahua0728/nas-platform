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

from nas.audit import snapshot_task_context, write_nas_operation_log
from nas.models import NasMetric, NasResult, NasTask
from nas.services import close_task_logger, mark_task_running, setup_task_logger

from .genotypes import genotype_to_dict
from .retrain import run_retrain as _run_retrain
from .train import TaskCancelled, run_search
from .visualize import render_task_arch_image

logger = logging.getLogger(__name__)


def _log_task_failed(task, phase, error_msg):
    write_nas_operation_log(
        action_type="task_failed",
        summary=f"任务「{task.task_name}」{'重训' if phase == 'retrain' else '搜索'}失败",
        success=False,
        error_msg=error_msg,
        biz_context=snapshot_task_context(task, phase),
        creator=task.creator,
    )


class TaskCallbacks:
    """训练循环回调: 每轮写NasMetric并更新任务进度; 每轮检查任务是否被取消; 每轮写任务日志
    phase: search=架构搜索 retrain=重训评估, 指标分阶段存储"""

    def __init__(self, task_id, total_epochs, task_logger=None, phase="search"):
        self.task_id = task_id
        self.total_epochs = total_epochs
        self.task_logger = task_logger
        self.phase = phase

    def log(self, msg, *args):
        """写任务日志文件(供前端实时查看), 未配置logger时静默"""
        if self.task_logger:
            self.task_logger.info(msg, *args)

    def on_epoch(self, epoch, metrics):
        close_old_connections()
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

    def on_epoch_start(self, epoch):
        """一轮开始即回写轮次, 避免整轮结束前界面一直停在 0/N"""
        close_old_connections()
        NasTask.objects.filter(id=self.task_id, status="running").update(
            current_epoch=epoch, last_heartbeat_time=timezone.now()
        )
        self.log("开始 epoch %s/%s", epoch, self.total_epochs)

    def heartbeat(self, msg=None):
        """建网/读数据等长步骤中维持心跳, 并可选写一条任务日志"""
        close_old_connections()
        NasTask.objects.filter(id=self.task_id, status="running").update(
            last_heartbeat_time=timezone.now()
        )
        if msg:
            self.log(msg)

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

    if task.status not in ("pending", "running"):
        return

    # 建立任务独立日志文件并回写路径, 供前端实时查看训练过程
    task_logger, log_path = setup_task_logger(task_id)
    NasTask.objects.filter(id=task_id).update(log_path=log_path)

    try:
        if not mark_task_running(task_id, "search"):
            task_logger.info("========== 任务已取消, 跳过架构搜索 ==========")
            return
        total_epochs = task.total_epochs or int(task.params.get("epochs", 1))
        task_logger.info(
            "========== 架构搜索开始 | 算法:%s | 数据集:%s | 总轮次:%s ==========",
            task.algorithm.name, task.dataset.name, total_epochs,
        )
        task_logger.info("任务参数: %s", task.params)
        callbacks = TaskCallbacks(task_id, total_epochs, task_logger=task_logger, phase="search")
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
                "flops_m": result.get("flops_m"),
                "arch_image": arch_image,
            },
        )
        NasTask.objects.filter(id=task_id).update(
            status="success", progress=100, finished_time=timezone.now()
        )
        task_logger.info(
            "========== 搜索完成 | 最优准确率:%s%% | 最优轮次:%s | 参数量:%sM | 计算量:%s MFLOPs ==========",
            result["best_acc"], result["best_epoch"], result["params_m"], result.get("flops_m"),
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
        error_msg = f"{e}\n{traceback.format_exc()}"[:2000]
        NasTask.objects.filter(id=task_id).update(
            status="failed", error_msg=error_msg, finished_time=timezone.now(),
        )
        _log_task_failed(task, "search", error_msg)
    finally:
        close_task_logger(task_id)
        close_old_connections()


def run_retrain(task_id):
    """重训评估入口: 按搜索产出的genotype构建派生网络从头训练, 以测试集精度评估架构"""
    close_old_connections()
    try:
        task = NasTask.objects.select_related("algorithm", "dataset").get(id=task_id)
    except NasTask.DoesNotExist:
        return

    result = NasResult.objects.filter(task_id=task_id).first()
    if not result or not result.genotype:
        error_msg = "无搜索出的架构(genotype), 请先完成架构搜索"
        NasTask.objects.filter(id=task_id).update(
            status="failed", error_msg=error_msg, finished_time=timezone.now(),
        )
        _log_task_failed(task, "retrain", error_msg)
        return

    if task.status not in ("pending", "running"):
        return

    task_logger, log_path = setup_task_logger(task_id)
    NasTask.objects.filter(id=task_id).update(log_path=log_path)

    try:
        if not mark_task_running(task_id, "retrain"):
            task_logger.info("========== 任务已取消, 跳过重训评估 ==========")
            return
        params = task.retrain_params or {}
        total_epochs = int(params.get("epochs", 1))
        task_logger.info(
            "========== 重训评估开始 | 算法:%s | 数据集:%s | 总轮次:%s ==========",
            task.algorithm.name, task.dataset.name, total_epochs,
        )
        task_logger.info("重训参数: %s", params)
        callbacks = TaskCallbacks(task_id, total_epochs, task_logger=task_logger, phase="retrain")
        ret = _run_retrain(task, params, callbacks, result.genotype)

        NasResult.objects.filter(task_id=task_id).update(
            eval_best_acc=ret["best_acc"],
            eval_best_epoch=ret["best_epoch"],
            model_path=ret.get("model_rel_path"),
            params_m=ret["params_m"],
            flops_m=ret.get("flops_m"),
        )
        NasTask.objects.filter(id=task_id).update(
            status="success", progress=100, finished_time=timezone.now()
        )
        task_logger.info(
            "========== 重训完成 | 测试集最优准确率:%s%% | 最优轮次:%s | 参数量:%sM | 计算量:%s MFLOPs ==========",
            ret["best_acc"], ret["best_epoch"], ret["params_m"], ret.get("flops_m"),
        )
        logger.info("NAS task %s retrain success, eval_best_acc=%s", task_id, ret["best_acc"])
    except TaskCancelled:
        NasTask.objects.filter(id=task_id).update(status="cancelled", finished_time=timezone.now())
        task_logger.info("========== 重训任务已被取消 ==========")
        logger.info("NAS task %s retrain cancelled", task_id)
    except Exception as e:
        logger.exception("NAS task %s retrain failed", task_id)
        task_logger.error("重训执行失败: %s", e)
        task_logger.error(traceback.format_exc())
        error_msg = f"{e}\n{traceback.format_exc()}"[:2000]
        NasTask.objects.filter(id=task_id).update(
            status="failed", error_msg=error_msg, finished_time=timezone.now(),
        )
        _log_task_failed(task, "retrain", error_msg)
    finally:
        close_task_logger(task_id)
        close_old_connections()
