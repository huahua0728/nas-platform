# -*- coding: utf-8 -*-
"""
NAS 任务结果打包: genotype / 架构图 / 搜索与重训曲线, 供开源演示与交作业带走
"""
import csv
import io
import json
import os
import zipfile

from django.conf import settings

from nas.algorithms.capabilities import algorithm_has_feature, get_effective_capabilities
from nas.algorithms.darts.genotypes import alphas_to_genotype_dict
from nas.models import NasMetric, NasResult
from nas.reproducibility import build_reproduce_script, capture_env_snapshot


def _safe_name(text):
    raw = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in str(text or "task"))
    return raw.strip("._") or "task"


def _metric_rows(metrics, include_extra=False):
    rows = []
    for m in metrics:
        row = {
            "phase": m.phase,
            "epoch": m.epoch,
            "train_loss": m.train_loss,
            "train_acc": m.train_acc,
            "val_loss": m.val_loss,
            "val_acc": m.val_acc,
        }
        if include_extra:
            extra = m.extra or {}
            row["extra_phase"] = extra.get("phase")
            row["sample_idx"] = extra.get("sample_idx")
            row["is_best"] = extra.get("is_best")
        rows.append(row)
    return rows


def _write_csv(zf, arcname, rows, fieldnames=None):
    if not rows:
        return
    fieldnames = fieldnames or list(rows[0].keys())
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    zf.writestr(arcname, buf.getvalue())


def _epoch_genotypes(metrics):
    """从每轮 alpha 还原当时的离散架构(旧任务 extra 里可能没有 genotype)"""
    items = []
    for m in metrics:
        extra = m.extra or {}
        alphas = extra.get("alphas") or {}
        genotype = alphas.get("genotype")
        if not genotype and alphas.get("normal") and alphas.get("reduce"):
            try:
                genotype = alphas_to_genotype_dict(alphas["normal"], alphas["reduce"], alphas.get("ops"))
            except Exception:
                genotype = None
        if genotype:
            items.append({"epoch": m.epoch, "val_acc": m.val_acc, "genotype": genotype})
    return items


def _sample_steps(metrics):
    """采样搜索: 从 NasMetric.extra 提取各随机架构评估步"""
    items = []
    for m in metrics:
        if (m.phase or "search") != "search":
            continue
        extra = m.extra or {}
        if extra.get("phase") != "sample":
            continue
        item = {
            "epoch": m.epoch,
            "sample_idx": extra.get("sample_idx"),
            "val_acc": m.val_acc,
            "val_loss": m.val_loss,
            "is_best": extra.get("is_best"),
        }
        if extra.get("genotype"):
            item["genotype"] = extra["genotype"]
        items.append(item)
    return items


def build_task_export_zip(task):
    """
    打包任务结果, 返回 (zip_bytes, filename)
    数据来源: NasTask / NasMetric / NasResult
    """
    result = NasResult.objects.filter(task_id=task.id).first()
    metrics = list(NasMetric.objects.filter(task_id=task.id).order_by("phase", "epoch"))
    if not result and not metrics:
        return None, None

    folder = f"nas-task-{task.id}-{_safe_name(task.task_name)}"
    search_metrics = [m for m in metrics if (m.phase or "search") == "search"]
    search_rows = _metric_rows(search_metrics, include_extra=True)
    retrain_rows = _metric_rows([m for m in metrics if m.phase == "retrain"])
    epoch_cells = _epoch_genotypes(search_metrics)
    sample_steps = _sample_steps(search_metrics)
    sample_history = None
    if result and isinstance(result.result_payload, dict):
        sample_history = result.result_payload.get("sample_history")
    has_sample_export = bool(sample_steps or sample_history) or algorithm_has_feature(
        getattr(task, "algorithm", None), "sample_metrics"
    )
    algo_caps = get_effective_capabilities(getattr(task, "algorithm", None))

    env_snapshot = task.env_snapshot or capture_env_snapshot(task, task.current_phase)
    config_yaml = {
        "task_id": task.id,
        "task_name": task.task_name,
        "algorithm": getattr(task.algorithm, "code", None),
        "dataset": getattr(task.dataset, "code", None),
        "search_params": task.params,
        "retrain_params": task.retrain_params,
        "env": env_snapshot,
    }
    summary = {
        "task_id": task.id,
        "task_name": task.task_name,
        "algorithm": getattr(task.algorithm, "name", None),
        "dataset": getattr(task.dataset, "name", None),
        "status": task.status,
        "phase": task.current_phase,
        "params": task.params,
        "retrain_params": task.retrain_params,
        "env_snapshot": env_snapshot,
        "metrics_note": {
            "search_acc": (
                "零成本代理分数(非精度), 仅用于架构排序, 不对账用"
                if result and result.is_zero_cost_score
                else "超网验证集准确率, 偏乐观, 不对账用"
            ),
            "retrain_acc": "派生网络在官方测试集上的准确率, 主结论",
            "params_flops": "派生网络口径, 不含辅助头, 一次前向",
        },
        "result": None,
    }
    if result:
        summary["result"] = {
            "best_acc": result.best_acc,
            "best_epoch": result.best_epoch,
            "eval_best_acc": result.eval_best_acc,
            "eval_best_epoch": result.eval_best_epoch,
            "params_m": result.params_m,
            "flops_m": result.flops_m,
            "genotype": result.genotype,
            "genotype_text": result.genotype_text,
        }

    readme = (
        "NAS 任务结果导出\n"
        f"任务: {task.task_name} (id={task.id})\n"
        f"算法: {getattr(task.algorithm, 'name', '-')}\n"
        f"数据集: {getattr(task.dataset, 'name', '-')}\n"
        "\n"
        "数据来源: NasTask / NasMetric / NasResult\n"
        "口径:\n"
        "- metrics_search.csv 的 acc 是搜索期超网验证集, 仅看搜索过程, 不是对外结论\n"
        "- metrics_retrain.csv 的 acc 是重训后官方测试集, 对比/交作业请用这一列\n"
        "- 参数量/FLOPs 为派生网络, 不含辅助头\n"
        "\n"
        "文件:\n"
        "- summary.json          任务与结果摘要\n"
        "- genotype.json         最终离散架构\n"
        "- genotype.txt          架构文本\n"
        "- epoch_genotypes.json  搜索过程每轮 argmax 出来的 cell(DARTS alpha 演化)\n"
        "- sample_history.json   随机采样各步验证精度(RSPS 等)\n"
        "- sample_genotypes.json 各采样步离散架构(若指标中已记录)\n"
        "- metrics_search.csv    搜索曲线(含 extra_phase/sample_idx/is_best)\n"
        "- sample_history.csv    采样步验证精度(若适用)\n"
        "- metrics_retrain.csv   重训曲线(若已重训)\n"
        "- arch.png              最终架构图(若已生成)\n"
        "- model.pth             重训最优权重(若已重训)\n"
        "- model.onnx            重训 ONNX(若 export_onnx=true)\n"
        "- config.json           完整参数与环境快照\n"
        "- reproduce.sh          复现说明脚本(含 CLI 命令)\n"
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"{folder}/README.txt", readme)
        zf.writestr(f"{folder}/summary.json", json.dumps(summary, ensure_ascii=False, indent=2))
        zf.writestr(
            f"{folder}/config.json",
            json.dumps(config_yaml, ensure_ascii=False, indent=2),
        )
        zf.writestr(
            f"{folder}/reproduce.sh",
            build_reproduce_script(
                task.id,
                getattr(task.algorithm, "code", None) or "unknown",
                search_steps=algo_caps.get("search_steps", "epochs"),
                search_steps_fields=algo_caps.get("search_steps_fields"),
                search_params=task.params,
            ),
        )
        if result and result.genotype:
            zf.writestr(f"{folder}/genotype.json", json.dumps(result.genotype, ensure_ascii=False, indent=2))
        if result and result.genotype_text:
            zf.writestr(f"{folder}/genotype.txt", result.genotype_text + "\n")
        if epoch_cells:
            zf.writestr(f"{folder}/epoch_genotypes.json", json.dumps(epoch_cells, ensure_ascii=False, indent=2))
        if sample_history:
            zf.writestr(
                f"{folder}/sample_history.json",
                json.dumps(sample_history, ensure_ascii=False, indent=2),
            )
        if sample_steps:
            zf.writestr(
                f"{folder}/sample_genotypes.json",
                json.dumps(sample_steps, ensure_ascii=False, indent=2),
            )
        if search_rows:
            _write_csv(
                zf,
                f"{folder}/metrics_search.csv",
                search_rows,
                fieldnames=[
                    "phase", "epoch", "train_loss", "train_acc", "val_loss", "val_acc",
                    "extra_phase", "sample_idx", "is_best",
                ],
            )
        if sample_history and has_sample_export:
            history_rows = []
            for item in sample_history:
                if not isinstance(item, dict):
                    continue
                history_rows.append({
                    "sample": item.get("sample"),
                    "val_acc": item.get("val_acc"),
                    "step": item.get("step"),
                    "is_best": item.get("is_best"),
                })
            _write_csv(
                zf,
                f"{folder}/sample_history.csv",
                history_rows,
                fieldnames=["sample", "val_acc", "step", "is_best"],
            )
        if retrain_rows:
            _write_csv(zf, f"{folder}/metrics_retrain.csv", retrain_rows)
        if result and result.arch_image:
            img_path = os.path.join(settings.MEDIA_ROOT, result.arch_image)
            if os.path.isfile(img_path):
                zf.write(img_path, f"{folder}/arch.png")
        if result and result.model_path:
            model_path = os.path.join(settings.MEDIA_ROOT, result.model_path)
            if os.path.isfile(model_path):
                zf.write(model_path, f"{folder}/model.pth")
        artifacts = (result.artifacts or {}) if result else {}
        onnx_rel = artifacts.get("onnx")
        if onnx_rel:
            onnx_path = os.path.join(settings.MEDIA_ROOT, onnx_rel)
            if os.path.isfile(onnx_path):
                zf.write(onnx_path, f"{folder}/model.onnx")

    return buf.getvalue(), f"{folder}.zip"
