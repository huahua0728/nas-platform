# -*- coding: utf-8 -*-
"""
PC-DARTS算法运行器: 统一入口 run(task_id)
负责 从DB读任务参数 -> 执行搜索训练 -> 每轮回写指标 -> 结束回写结果

PC-DARTS (Partial Connection DARTS) 核心改进:
1. 部分连接: 每个中间节点只从 k 个前驱中采样, 减少内存开销
2. 边归一化: 对架构参数增加额外的边级 softmax 归一化

参考论文: PC-DARTS: Partial Channel Connections for Memory-Efficient Differentiable Architecture Search (ICLR 2020)
"""
import logging

from nas.algorithms.protocol import TaskCancelled
from nas.algorithms.runner_base import (
    begin_phase,
    cleanup_phase,
    load_task,
    make_callbacks,
    handle_task_cancelled,
    mark_success,
    record_phase_exception,
    require_search_genotype,
    setup_phase_logger,
    task_runnable,
)
from nas.models import NasResult
from nas.algorithms.darts.genotypes import genotype_to_dict
from nas.algorithms.darts.retrain import run_retrain as _run_retrain
from nas.algorithms.darts.visualize import render_task_arch_image

from .train import run_search

logger = logging.getLogger(__name__)


def render_artifacts(task_id, result):
    """可选钩子: 从 genotype 生成架构可视化图, 供 render_arch API 调用"""
    if not result or not result.genotype:
        return {}
    try:
        rel = render_task_arch_image(task_id, result.genotype)
        return {"arch_image": rel}
    except Exception as e:
        logger.warning("render_artifacts failed for task %s: %s", task_id, e)
        return {}


def run(task_id):
    """PC-DARTS任务执行入口(后台线程/Celery中调用)"""
    task = load_task(task_id)
    if not task_runnable(task):
        return

    task_logger = setup_phase_logger(task_id)
    callbacks = None

    try:
        if not begin_phase(task_id, "search"):
            task_logger.info("========== 任务已取消, 跳过架构搜索 ==========")
            return
        total_epochs = task.total_epochs or int(task.params.get("epochs", 1))
        task_logger.info(
            "========== PC-DARTS 架构搜索开始 | 算法:%s | 数据集:%s | 总轮次:%s ==========",
            task.algorithm.name, task.dataset.name, total_epochs,
        )
        task_logger.info("任务参数: %s", task.params)
        callbacks = make_callbacks(
            task_id, total_epochs, task_logger, "search", params=task.params,
        )
        result = run_search(task, task.params, callbacks)

        genotype = result["genotype"]
        genotype_dict = genotype_to_dict(genotype)
        arch_image = None
        try:
            arch_image = render_task_arch_image(task_id, genotype_dict)
            task_logger.info("架构图已生成: media/%s", arch_image)
        except Exception as e:
            task_logger.warning("架构图生成失败(不影响任务结果): %s", e)
        artifacts = {"arch_image": arch_image} if arch_image else {}
        NasResult.objects.update_or_create(
            task_id=task_id,
            defaults={
                "genotype": genotype_dict,
                "genotype_text": str(genotype),
                "result_summary": str(genotype)[:2000],
                "result_payload": {"genotype": genotype_dict},
                "artifacts": artifacts,
                "best_acc": result["best_acc"],
                "best_epoch": result["best_epoch"],
                "params_m": result["params_m"],
                "flops_m": result.get("flops_m"),
                "arch_image": arch_image,
            },
        )
        mark_success(task_id)
        task_logger.info(
            "========== PC-DARTS 搜索完成 | 最优准确率:%s%% | 最优轮次:%s | 参数量:%sM | 计算量:%s MFLOPs ==========",
            result["best_acc"], result["best_epoch"], result["params_m"], result.get("flops_m"),
        )
        task_logger.info("最终架构 genotype: %s", genotype)
        logger.info("NAS task %s success, best_acc=%s", task_id, result["best_acc"])
    except TaskCancelled:
        handle_task_cancelled(task_id, task_logger)
    except Exception as e:
        record_phase_exception(task_id, task, "search", e, task_logger)
    finally:
        cleanup_phase(task_id, callbacks)


def run_retrain(task_id):
    """重训评估入口: 按搜索产出的genotype构建派生网络从头训练, 以测试集精度评估架构"""
    task = load_task(task_id)
    if task is None:
        return

    result = require_search_genotype(task_id, task, phase="retrain")
    if result is None:
        return

    if not task_runnable(task):
        return

    task_logger = setup_phase_logger(task_id)
    callbacks = None

    try:
        if not begin_phase(task_id, "retrain"):
            task_logger.info("========== 任务已取消, 跳过重训评估 ==========")
            return
        params = task.retrain_params or {}
        total_epochs = int(params.get("epochs", 1))
        task_logger.info(
            "========== PC-DARTS 重训评估开始 | 算法:%s | 数据集:%s | 总轮次:%s ==========",
            task.algorithm.name, task.dataset.name, total_epochs,
        )
        task_logger.info("重训参数: %s", params)
        callbacks = make_callbacks(task_id, total_epochs, task_logger, "retrain", params=params)
        ret = _run_retrain(task, params, callbacks, result.genotype)

        artifacts = {}
        if ret.get("model_rel_path"):
            artifacts["model"] = ret["model_rel_path"]
        if ret.get("onnx_rel_path"):
            artifacts["onnx"] = ret["onnx_rel_path"]
        NasResult.objects.filter(task_id=task_id).update(
            eval_best_acc=ret["best_acc"],
            eval_best_epoch=ret["best_epoch"],
            model_path=ret.get("model_rel_path"),
            params_m=ret["params_m"],
            flops_m=ret.get("flops_m"),
            artifacts=artifacts,
        )
        mark_success(task_id)
        task_logger.info(
            "========== PC-DARTS 重训完成 | 测试集最优准确率:%s%% | 最优轮次:%s | 参数量:%sM | 计算量:%s MFLOPs ==========",
            ret["best_acc"], ret["best_epoch"], ret["params_m"], ret.get("flops_m"),
        )
        logger.info("NAS task %s retrain success, eval_best_acc=%s", task_id, ret["best_acc"])
    except TaskCancelled:
        handle_task_cancelled(task_id, task_logger, log_label="重训任务")
        logger.info("NAS task %s retrain cancelled", task_id)
    except Exception as e:
        record_phase_exception(task_id, task, "retrain", e, task_logger)
    finally:
        cleanup_phase(task_id, callbacks)
