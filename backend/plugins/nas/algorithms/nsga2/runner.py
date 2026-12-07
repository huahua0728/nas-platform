# -*- coding: utf-8 -*-
"""NSGA-II 算法运行器: 非支配排序遗传算法, 多目标(精度+参数量)架构搜索"""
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
from nas.algorithms.darts.genotypes import genotype_to_dict
from nas.algorithms.darts.retrain import run_retrain as _run_retrain
from nas.algorithms.darts.visualize import render_task_arch_image
from nas.algorithms.capabilities import resolve_search_total_steps
from nas.models import NasResult

from .search import run_search

logger = logging.getLogger(__name__)


def render_artifacts(task_id, result):
    if not result or not result.genotype:
        return {}
    try:
        rel = render_task_arch_image(task_id, result.genotype)
        return {"arch_image": rel}
    except Exception as e:
        logger.warning("NSGA-II render_artifacts failed for task %s: %s", task_id, e)
        return {}


def run(task_id):
    """NSGA-II 搜索任务入口"""
    task = load_task(task_id)
    if not task_runnable(task):
        return

    task_logger = setup_phase_logger(task_id)
    callbacks = None

    try:
        if not begin_phase(task_id, "search"):
            task_logger.info("========== 任务已取消, 跳过 NSGA-II 搜索 ==========")
            return

        params = task.params or {}
        total_epochs = int(
            task.total_epochs or resolve_search_total_steps(task.algorithm, params) or 1
        )
        warmup = int(params.get("warmup_epochs", 2))
        pop_size = int(params.get("population_size", 20))
        num_gens = int(params.get("num_generations", 30))
        task_logger.info(
            "========== NSGA-II 搜索开始 | 算法:%s | 数据集:%s | 预热:%s | 种群:%s | 代数:%s | 目标:[精度↑,参数量↓] ==========",
            task.algorithm.name, task.dataset.name, warmup, pop_size, num_gens,
        )
        task_logger.info("任务参数: %s", params)
        callbacks = make_callbacks(task_id, total_epochs, task_logger, "search", params=params)
        result = run_search(task, params, callbacks)

        genotype = result["genotype"]
        genotype_dict = genotype_to_dict(genotype)
        arch_image = None
        try:
            arch_image = render_task_arch_image(task_id, genotype_dict)
            task_logger.info("架构图已生成: media/%s", arch_image)
        except Exception as e:
            task_logger.warning("架构图生成失败(不影响任务结果): %s", e)

        artifacts = {"arch_image": arch_image} if arch_image else {}
        pareto = result.get("pareto_front", [])
        summary = (
            f"NSGA-II 在种群 {result['population_size']} × {result['num_generations']} 代进化后, "
            f"Pareto 前沿 {len(pareto)} 个解, 最优精度 {result['best_acc']}%"
        )
        NasResult.objects.update_or_create(
            task_id=task_id,
            defaults={
                "genotype": genotype_dict,
                "genotype_text": str(genotype),
                "result_summary": summary,
                "result_payload": {
                    "genotype": genotype_dict,
                    "algorithm": "nsga2",
                    "population_size": result["population_size"],
                    "num_generations": result["num_generations"],
                    "pareto_front": pareto,
                    "generation_history": result.get("generation_history", []),
                    "multi_objective": True,
                    "objectives": ["val_acc", "params_m"],
                },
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
            "========== NSGA-II 搜索完成 | Pareto前沿:%s个解 | 最优精度:%s%% | 参数量:%sM ==========",
            len(pareto), result["best_acc"], result["params_m"],
        )
        task_logger.info("最终架构 genotype: %s", genotype)
        logger.info("NAS NSGA-II task %s success, best_acc=%s, pareto_size=%d", task_id, result["best_acc"], len(pareto))
    except TaskCancelled:
        handle_task_cancelled(task_id, task_logger)
    except Exception as e:
        record_phase_exception(task_id, task, "search", e, task_logger, log_prefix="NAS NSGA-II task")
    finally:
        cleanup_phase(task_id, callbacks)


def run_retrain(task_id):
    """重训评估: 复用 DARTS 派生网络训练流程"""
    task = load_task(task_id)
    if task is None:
        return

    result = require_search_genotype(
        task_id, task, phase="retrain",
        missing_msg="无搜索出的架构(genotype), 请先完成 NSGA-II 搜索",
    )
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
            "========== NSGA-II 重训评估开始 | 数据集:%s | 总轮次:%s ==========",
            task.dataset.name, total_epochs,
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
            "========== NSGA-II 重训完成 | 测试集最优准确率:%s%% | 最优轮次:%s ==========",
            ret["best_acc"], ret["best_epoch"],
        )
        logger.info("NAS NSGA-II task %s retrain success, eval_best_acc=%s", task_id, ret["best_acc"])
    except TaskCancelled:
        handle_task_cancelled(task_id, task_logger, log_label="重训任务")
    except Exception as e:
        record_phase_exception(task_id, task, "retrain", e, task_logger, log_prefix="NAS NSGA-II task")
    finally:
        cleanup_phase(task_id, callbacks)
