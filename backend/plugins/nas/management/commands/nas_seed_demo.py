# -*- coding: utf-8 -*-
"""导入演示任务(合成指标, 无需真实训练): python manage.py nas_seed_demo"""
from django.core.management.base import BaseCommand
from django.utils import timezone

from nas.algorithms.darts.genotypes import DARTS_V1, DARTS_V2, genotype_to_dict
from nas.models import NasAlgorithm, NasDataset, NasMetric, NasResult, NasTask
from nas.reproducibility import capture_env_snapshot

DARTS_DEMO_NAME = "【演示】DARTS · MNIST 快速搜索"
RSPS_DEMO_NAME = "【演示】RSPS · MNIST 快速搜索"
SNAS_DEMO_NAME = "【演示】SNAS · MNIST 快速搜索"
RE_DEMO_NAME = "【演示】RE · MNIST 快速搜索"

_DEMO_ALPHA_OPS = [
    "none",
    "max_pool_3x3",
    "avg_pool_3x3",
    "skip_connect",
    "sep_conv_3x3",
    "sep_conv_5x5",
    "dil_conv_3x3",
    "dil_conv_5x5",
]


def _demo_alphas(epoch, total_epochs, genotype_dict):
    """合成 alphas 快照, 供架构演化图展示(无需真实训练)"""
    dominant = min(4 + (epoch % 3), 7)
    strength = round(0.55 + epoch / float(max(total_epochs, 1)) * 0.35, 4)
    remainder = round((1.0 - strength) / 7.0, 4)

    def _edge_row():
        row = [remainder] * 8
        row[dominant] = strength
        return [round(v, 4) for v in row]

    return {
        "ops": list(_DEMO_ALPHA_OPS),
        "normal": [_edge_row() for _ in range(14)],
        "reduce": [_edge_row() for _ in range(14)],
        "genotype": genotype_dict,
    }


def _seed_darts_demo(dataset):
    params = {"epochs": 5, "batch_size": 64, "init_channels": 8, "layers": 4, "device": "cpu"}
    task = NasTask(
        task_name=DARTS_DEMO_NAME,
        algorithm=NasAlgorithm.objects.get(code="darts"),
        dataset=dataset,
        params=params,
        status="success",
        current_phase="search",
        progress=100,
        current_epoch=5,
        total_epochs=5,
        started_time=timezone.now(),
        finished_time=timezone.now(),
    )
    task.env_snapshot = capture_env_snapshot(task, phase="search")
    task.save()

    for epoch in range(1, 6):
        NasMetric.objects.create(
            task=task,
            phase="search",
            epoch=epoch,
            train_loss=round(2.2 - epoch * 0.15, 4),
            train_acc=round(40 + epoch * 8.5, 2),
            val_loss=round(2.0 - epoch * 0.12, 4),
            val_acc=round(38 + epoch * 7.8, 2),
            extra={"lr": 0.02},
        )

    genotype_dict = genotype_to_dict(DARTS_V1)
    NasResult.objects.create(
        task=task,
        genotype=genotype_dict,
        genotype_text=str(DARTS_V1),
        best_acc=77.8,
        best_epoch=5,
        params_m=0.42,
        flops_m=12.5,
    )
    return task


def _seed_rsps_demo(dataset):
    warmup_epochs = 1
    num_samples = 4
    total = warmup_epochs + num_samples
    params = {
        "warmup_epochs": warmup_epochs,
        "num_samples": num_samples,
        "init_channels": 8,
        "layers": 4,
        "batch_size": 32,
        "max_batches": 4,
        "device": "cpu",
        "seed": 2,
    }
    task = NasTask(
        task_name=RSPS_DEMO_NAME,
        algorithm=NasAlgorithm.objects.get(code="rsps"),
        dataset=dataset,
        params=params,
        status="success",
        current_phase="search",
        progress=100,
        current_epoch=total,
        total_epochs=total,
        started_time=timezone.now(),
        finished_time=timezone.now(),
    )
    task.env_snapshot = capture_env_snapshot(task, phase="search")
    task.save()

    # 预热 1 步
    NasMetric.objects.create(
        task=task,
        phase="search",
        epoch=1,
        train_loss=2.05,
        train_acc=42.5,
        val_loss=1.92,
        val_acc=48.2,
        extra={"phase": "warmup", "warmup_epoch": 1, "lr": 0.025, "epoch_time_s": 12.3},
    )

    # 采样 4 步: 验证精度逐步分化, 第 3 个采样最优
    sample_val_accs = [52.1, 55.8, 61.4, 54.3]
    best_sample_idx = sample_val_accs.index(max(sample_val_accs)) + 1
    sample_history = []
    best_acc = 48.2
    best_epoch = 1
    for i, val_acc in enumerate(sample_val_accs, start=1):
        epoch = 1 + i
        is_best = i == best_sample_idx
        if val_acc > best_acc:
            best_acc = val_acc
            best_epoch = epoch
        sample_history.append({"sample": i, "val_acc": val_acc})
        NasMetric.objects.create(
            task=task,
            phase="search",
            epoch=epoch,
            train_loss=None,
            train_acc=None,
            val_loss=round(2.0 - val_acc * 0.008, 4),
            val_acc=val_acc,
            extra={
                "phase": "sample",
                "sample_idx": i,
                "num_samples": num_samples,
                "epoch_time_s": round(3.5 + i * 0.4, 1),
                "is_best": is_best,
            },
        )

    genotype_dict = genotype_to_dict(DARTS_V2)
    NasResult.objects.create(
        task=task,
        genotype=genotype_dict,
        genotype_text=str(DARTS_V2),
        result_summary=f"RSPS 在 {num_samples} 个随机架构中选出最优, 验证精度 {best_acc}% (第 {best_epoch} 步)",
        result_payload={
            "genotype": genotype_dict,
            "algorithm": "rsps",
            "samples_evaluated": num_samples,
            "sample_history": sample_history,
        },
        best_acc=best_acc,
        best_epoch=best_epoch,
        params_m=0.38,
        flops_m=11.2,
    )
    return task


def _seed_snas_demo(dataset):
    epochs = 5
    params = {
        "epochs": epochs,
        "batch_size": 64,
        "init_channels": 8,
        "layers": 4,
        "arch_learning_rate": 0.0003,
        "temperature": 1.0,
        "device": "cpu",
        "seed": 2,
    }
    task = NasTask(
        task_name=SNAS_DEMO_NAME,
        algorithm=NasAlgorithm.objects.get(code="snas"),
        dataset=dataset,
        params=params,
        status="success",
        current_phase="search",
        progress=100,
        current_epoch=epochs,
        total_epochs=epochs,
        started_time=timezone.now(),
        finished_time=timezone.now(),
    )
    task.env_snapshot = capture_env_snapshot(task, phase="search")
    task.save()

    genotype_dict = genotype_to_dict(DARTS_V1)
    tau_start = float(params["temperature"])
    for epoch in range(1, epochs + 1):
        temperature = round(tau_start + (0.1 - tau_start) * (epoch - 1) / max(epochs - 1, 1), 4)
        NasMetric.objects.create(
            task=task,
            phase="search",
            epoch=epoch,
            train_loss=round(2.15 - epoch * 0.14, 4),
            train_acc=round(39 + epoch * 8.2, 2),
            val_loss=round(1.98 - epoch * 0.11, 4),
            val_acc=round(37 + epoch * 7.5, 2),
            extra={
                "lr": 0.025,
                "arch_lr": params["arch_learning_rate"],
                "temperature": temperature,
                "epoch_time_s": round(18.0 + epoch * 1.2, 1),
                "alphas": _demo_alphas(epoch, epochs, genotype_dict),
            },
        )

    NasResult.objects.create(
        task=task,
        genotype=genotype_dict,
        genotype_text=str(DARTS_V1),
        best_acc=75.6,
        best_epoch=epochs,
        params_m=0.41,
        flops_m=12.1,
    )
    return task


def _seed_re_demo(dataset):
    warmup_epochs = 1
    population_size = 4
    num_cycles = 4
    total = warmup_epochs + population_size + num_cycles
    params = {
        "warmup_epochs": warmup_epochs,
        "population_size": population_size,
        "num_cycles": num_cycles,
        "init_channels": 8,
        "layers": 4,
        "batch_size": 32,
        "max_batches": 4,
        "device": "cpu",
        "seed": 2,
    }
    task = NasTask(
        task_name=RE_DEMO_NAME,
        algorithm=NasAlgorithm.objects.get(code="re"),
        dataset=dataset,
        params=params,
        status="success",
        current_phase="search",
        progress=100,
        current_epoch=total,
        total_epochs=total,
        started_time=timezone.now(),
        finished_time=timezone.now(),
    )
    task.env_snapshot = capture_env_snapshot(task, phase="search")
    task.save()

    NasMetric.objects.create(
        task=task,
        phase="search",
        epoch=1,
        train_loss=2.08,
        train_acc=41.0,
        val_loss=1.95,
        val_acc=47.5,
        extra={"phase": "warmup", "warmup_epoch": 1, "lr": 0.025, "epoch_time_s": 11.8},
    )

    init_val_accs = [50.2, 53.6, 56.1, 54.0]
    cycle_val_accs = [57.3, 55.9, 59.8, 58.2]
    cycle_history = []
    best_acc = 47.5
    best_epoch = 1
    epoch_cursor = 1

    for i, val_acc in enumerate(init_val_accs, start=1):
        epoch_cursor += 1
        is_best = val_acc > best_acc
        if is_best:
            best_acc = val_acc
            best_epoch = epoch_cursor
        cycle_history.append({"cycle": i, "step": epoch_cursor, "phase": "init", "val_acc": val_acc, "is_best": is_best})
        NasMetric.objects.create(
            task=task,
            phase="search",
            epoch=epoch_cursor,
            val_loss=round(2.0 - val_acc * 0.008, 4),
            val_acc=val_acc,
            extra={
                "phase": "init",
                "init_idx": i,
                "population_size": population_size,
                "epoch_time_s": round(3.2 + i * 0.3, 1),
                "genotype": genotype_to_dict(DARTS_V1 if i % 2 else DARTS_V2),
                "is_best": is_best,
            },
        )

    for i, val_acc in enumerate(cycle_val_accs, start=1):
        epoch_cursor += 1
        is_best = val_acc > best_acc
        if is_best:
            best_acc = val_acc
            best_epoch = epoch_cursor
        cycle_history.append({
            "cycle": i, "step": epoch_cursor, "phase": "cycle", "val_acc": val_acc, "is_best": is_best,
        })
        NasMetric.objects.create(
            task=task,
            phase="search",
            epoch=epoch_cursor,
            val_loss=round(2.0 - val_acc * 0.008, 4),
            val_acc=val_acc,
            extra={
                "phase": "cycle",
                "cycle_idx": i,
                "num_cycles": num_cycles,
                "epoch_time_s": round(3.8 + i * 0.35, 1),
                "genotype": genotype_to_dict(DARTS_V2 if i % 2 else DARTS_V1),
                "is_best": is_best,
            },
        )

    genotype_dict = genotype_to_dict(DARTS_V2)
    NasResult.objects.create(
        task=task,
        genotype=genotype_dict,
        genotype_text=str(DARTS_V2),
        result_summary=(
            f"RE 在种群 {population_size} + {num_cycles} 轮进化后选出最优, "
            f"验证精度 {best_acc}% (第 {best_epoch} 步)"
        ),
        result_payload={
            "genotype": genotype_dict,
            "algorithm": "re",
            "population_size": population_size,
            "num_cycles": num_cycles,
            "cycle_history": cycle_history,
        },
        best_acc=best_acc,
        best_epoch=best_epoch,
        params_m=0.39,
        flops_m=11.5,
    )
    return task


class Command(BaseCommand):
    help = "创建 DARTS / RSPS / SNAS / RE 演示任务(含曲线与架构, 无需真实训练)"

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true", help="若已存在演示任务则先删除再重建")
        parser.add_argument(
            "--only",
            choices=("darts", "rsps", "snas", "re", "all"),
            default="all",
            help="仅创建指定算法的演示任务(默认 all)",
        )

    def handle(self, *args, **options):
        darts_algo = NasAlgorithm.objects.filter(code="darts").first()
        rsps_algo = NasAlgorithm.objects.filter(code="rsps").first()
        snas_algo = NasAlgorithm.objects.filter(code="snas").first()
        re_algo = NasAlgorithm.objects.filter(code="re").first()
        dataset = NasDataset.objects.filter(code="mnist").first()
        if not dataset:
            self.stderr.write("请先执行 migrate, 确保 MNIST 已预置")
            return

        only = options.get("only") or "all"
        need_darts = only in ("darts", "all")
        need_rsps = only in ("rsps", "all")
        need_snas = only in ("snas", "all")
        need_re = only in ("re", "all")

        if need_darts and not darts_algo:
            self.stderr.write("缺少 DARTS 算法记录, 请先 migrate")
            return
        if need_rsps and not rsps_algo:
            self.stderr.write("缺少 RSPS 算法记录, 请先 migrate")
            return
        if need_snas and not snas_algo:
            self.stderr.write("缺少 SNAS 算法记录, 请先 migrate")
            return
        if need_re and not re_algo:
            self.stderr.write("缺少 RE 算法记录, 请先 migrate")
            return

        created = []
        for demo_name, seed_fn, enabled in (
            (DARTS_DEMO_NAME, _seed_darts_demo, need_darts),
            (RSPS_DEMO_NAME, _seed_rsps_demo, need_rsps),
            (SNAS_DEMO_NAME, _seed_snas_demo, need_snas),
            (RE_DEMO_NAME, _seed_re_demo, need_re),
        ):
            if not enabled:
                continue
            existing = NasTask.objects.filter(task_name=demo_name).first()
            if existing and not options.get("force"):
                self.stdout.write(self.style.WARNING(f"{demo_name} 已存在 (id={existing.id}), 使用 --force 重建"))
                continue
            if existing:
                existing.delete()
            task = seed_fn(dataset)
            created.append(task)

        if not created:
            return
        ids = ", ".join(str(t.id) for t in created)
        self.stdout.write(self.style.SUCCESS(f"演示任务已创建: id={ids}, 请在「任务管理」打开详情查看"))
