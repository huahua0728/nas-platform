# -*- coding: utf-8 -*-
"""
零成本代理算法 Runner 工厂: SynFlow / NASWOT / SNIP / GraSP 共用同一套
任务加载/日志/取消/重训样板, 各算法 runner.py 仅声明 code 与展示名。
"""
import importlib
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


def make_zero_cost_runner(code, display_name, score_name):
    """生成 (run, run_retrain, render_artifacts) 三元组, 满足平台 Runner 契约"""
    logger = logging.getLogger(f"nas.algorithms.{code}.runner")
    search_module = importlib.import_module(f"nas.algorithms.{code}.search")

    def render_artifacts(task_id, result):
        if not result or not result.genotype:
            return {}
        try:
            rel = render_task_arch_image(task_id, result.genotype)
            return {"arch_image": rel}
        except Exception as e:
            logger.warning("%s render_artifacts failed for task %s: %s", display_name, task_id, e)
            return {}

    def run(task_id):
        task = load_task(task_id)
        if not task_runnable(task):
            return

        task_logger = setup_phase_logger(task_id)
        callbacks = None

        try:
            if not begin_phase(task_id, "search"):
                task_logger.info("========== 任务已取消, 跳过 %s ==========", display_name)
                return

            params = task.params or {}
            total_epochs = int(
                task.total_epochs or resolve_search_total_steps(task.algorithm, params) or 1
            )
            num_samples = int(params.get("num_samples", 20))
            task_logger.info(
                "========== %s 开始 | 算法:%s | 数据集:%s | 候选:%s个 | 零成本无需训练 ==========",
                display_name, task.algorithm.name, task.dataset.name, num_samples,
            )
            task_logger.info("任务参数: %s", params)
            callbacks = make_callbacks(task_id, total_epochs, task_logger, "search", params=params)
            result = search_module.run_search(task, params, callbacks)

            genotype = result["genotype"]
            genotype_dict = genotype_to_dict(genotype)
            arch_image = None
            try:
                arch_image = render_task_arch_image(task_id, genotype_dict)
                task_logger.info("架构图已生成: media/%s", arch_image)
            except Exception as e:
                task_logger.warning("架构图生成失败(不影响任务结果): %s", e)

            artifacts = {"arch_image": arch_image} if arch_image else {}
            summary = (
                f"{display_name} 在 {result['samples_evaluated']} 个随机架构中按{score_name}选出最优, "
                f"代理分数 {result['best_acc']} (第 {result['best_epoch']} 步)。"
                f"注意: 代理分数非精度, 最终性能请通过重训评估验证。"
            )
            NasResult.objects.update_or_create(
                task_id=task_id,
                defaults={
                    "genotype": genotype_dict,
                    "genotype_text": str(genotype),
                    "result_summary": summary,
                    "result_payload": {
                        "genotype": genotype_dict,
                        "algorithm": code,
                        "score_name": score_name,
                        "samples_evaluated": result["samples_evaluated"],
                        "sample_history": result.get("sample_history", []),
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
                "========== %s 完成 | 最优代理分数:%s | 步次:%s | 参数量:%sM ==========",
                display_name, result["best_acc"], result["best_epoch"], result["params_m"],
            )
            task_logger.info("最终架构 genotype: %s", genotype)
            logger.info("NAS %s task %s success, best_score=%s", code, task_id, result["best_acc"])
        except TaskCancelled:
            handle_task_cancelled(task_id, task_logger)
        except Exception as e:
            record_phase_exception(task_id, task, "search", e, task_logger, log_prefix=f"NAS {display_name} task")
        finally:
            cleanup_phase(task_id, callbacks)

    def run_retrain(task_id):
        """重训评估: 复用 DARTS 派生网络训练流程, 验证代理分数选出的架构"""
        task = load_task(task_id)
        if task is None:
            return

        result = require_search_genotype(
            task_id, task, phase="retrain",
            missing_msg=f"无搜索出的架构(genotype), 请先完成 {display_name}",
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
                "========== %s 重训评估开始 | 数据集:%s | 总轮次:%s ==========",
                display_name, task.dataset.name, total_epochs,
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
                "========== %s 重训完成 | 测试集最优准确率:%s%% | 最优轮次:%s ==========",
                display_name, ret["best_acc"], ret["best_epoch"],
            )
            logger.info("NAS %s task %s retrain success, eval_best_acc=%s", code, task_id, ret["best_acc"])
        except TaskCancelled:
            handle_task_cancelled(task_id, task_logger, log_label="重训任务")
        except Exception as e:
            record_phase_exception(task_id, task, "retrain", e, task_logger, log_prefix=f"NAS {display_name} task")
        finally:
            cleanup_phase(task_id, callbacks)

    return run, run_retrain, render_artifacts