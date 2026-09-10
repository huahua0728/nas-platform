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

from nas.algorithms.darts.genotypes import alphas_to_genotype_dict
from nas.models import NasMetric, NasResult


def _safe_name(text):
    raw = "".join(ch if ch.isalnum() or ch in "-_." else "_" for ch in str(text or "task"))
    return raw.strip("._") or "task"


def _metric_rows(metrics):
    rows = []
    for m in metrics:
        rows.append({
            "phase": m.phase,
            "epoch": m.epoch,
            "train_loss": m.train_loss,
            "train_acc": m.train_acc,
            "val_loss": m.val_loss,
            "val_acc": m.val_acc,
        })
    return rows


def _write_csv(zf, arcname, rows):
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=["phase", "epoch", "train_loss", "train_acc", "val_loss", "val_acc"])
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
    search_rows = _metric_rows([m for m in metrics if (m.phase or "search") == "search"])
    retrain_rows = _metric_rows([m for m in metrics if m.phase == "retrain"])
    epoch_cells = _epoch_genotypes([m for m in metrics if (m.phase or "search") == "search"])

    summary = {
        "task_id": task.id,
        "task_name": task.task_name,
        "algorithm": getattr(task.algorithm, "name", None),
        "dataset": getattr(task.dataset, "name", None),
        "status": task.status,
        "phase": task.current_phase,
        "params": task.params,
        "retrain_params": task.retrain_params,
        "metrics_note": {
            "search_acc": "超网验证集准确率, 偏乐观, 不对账用",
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
        "- epoch_genotypes.json  搜索过程每轮 argmax 出来的 cell\n"
        "- metrics_search.csv    搜索曲线\n"
        "- metrics_retrain.csv   重训曲线(若已重训)\n"
        "- arch.png              最终架构图(若已生成)\n"
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"{folder}/README.txt", readme)
        zf.writestr(f"{folder}/summary.json", json.dumps(summary, ensure_ascii=False, indent=2))
        if result and result.genotype:
            zf.writestr(f"{folder}/genotype.json", json.dumps(result.genotype, ensure_ascii=False, indent=2))
        if result and result.genotype_text:
            zf.writestr(f"{folder}/genotype.txt", result.genotype_text + "\n")
        if epoch_cells:
            zf.writestr(f"{folder}/epoch_genotypes.json", json.dumps(epoch_cells, ensure_ascii=False, indent=2))
        if search_rows:
            _write_csv(zf, f"{folder}/metrics_search.csv", search_rows)
        if retrain_rows:
            _write_csv(zf, f"{folder}/metrics_retrain.csv", retrain_rows)
        if result and result.arch_image:
            img_path = os.path.join(settings.MEDIA_ROOT, result.arch_image)
            if os.path.isfile(img_path):
                zf.write(img_path, f"{folder}/arch.png")

    return buf.getvalue(), f"{folder}.zip"
