# -*- coding: utf-8 -*-
"""任务可复现: 训练开始时采集运行环境快照, 导出时写入 config / reproduce 脚本"""
import platform
import subprocess
import sys


def capture_env_snapshot(task=None, phase="search"):
    """采集 Python / PyTorch / CUDA / Git 等信息, 供导出与排障"""
    snap = {
        "python": sys.version.split()[0],
        "platform": platform.platform(),
        "phase": phase,
    }
    try:
        import torch

        snap["torch"] = torch.__version__
        snap["torchvision"] = __import__("torchvision").__version__
        snap["cuda_available"] = bool(torch.cuda.is_available())
        if torch.cuda.is_available():
            snap["cuda"] = torch.version.cuda
            snap["gpu"] = torch.cuda.get_device_name(0)
        elif hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
            snap["device"] = "mps"
    except Exception:
        snap["torch"] = None

    try:
        snap["git_commit"] = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2,
        ).strip()
    except Exception:
        snap["git_commit"] = None

    if task is not None:
        snap["task_id"] = task.id
        snap["algorithm"] = getattr(task.algorithm, "code", None)
        snap["dataset"] = getattr(task.dataset, "code", None)
        snap["params"] = task.params if phase == "search" else (task.retrain_params or task.params)
    return snap


def build_reproduce_script(
    task_id,
    algorithm_code="unknown",
    search_steps="epochs",
    search_params=None,
    search_steps_fields=None,
):
    """生成最小复现说明脚本(需在本仓库 backend 目录执行)"""
    search_params = search_params or {}
    algo_label = algorithm_code or "unknown"
    lines = [
        "#!/usr/bin/env bash",
        f"# NAS 任务 #{task_id} 复现脚本 (需已安装依赖并完成 migrate/init)",
        "set -euo pipefail",
        'SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"',
        'cd "$SCRIPT_DIR/../../.." 2>/dev/null || cd backend',
        "echo \"=== NAS 任务复现 ===\"",
        "echo \"1. 确认 Celery Worker 已启动:\"",
        "echo \"   celery -A application worker -l info --pool=solo --concurrency=1\"",
        "echo \"\"",
        "echo \"2. CLI 复现(推荐, 在本仓库 backend 目录执行):\"",
        "echo \"   python manage.py nas_reproduce --from-export <本ZIP路径>\"",
        "echo \"   # 或从 config.json 创建并提交:\"",
        "echo \"   python manage.py nas_submit --create --config $SCRIPT_DIR/config.json --phase search\"",
        "echo \"   # 搜索完成后提交重训:\"",
        "echo \"   python manage.py nas_submit --task-id <新任务ID> --phase retrain\"",
        "echo \"\"",
        "echo \"3. Web/API: 查看 config.json 参数, 创建任务后 submit/retrain\"",
        f"echo \"原任务 ID: {task_id} | 算法: {algo_label}\"",
    ]
    fields = list(search_steps_fields or [])
    if not fields:
        fields = ["warmup_epochs", "num_samples"] if search_steps == "warmup_plus_samples" else ["epochs"]
    if search_steps == "warmup_plus_samples":
        lines.extend([
            "echo \"\"",
            "echo \"本算法为采样搜索: 进度总步数 = 各步数字段之和\"",
        ])
    else:
        lines.extend([
            "echo \"\"",
            "echo \"本算法搜索进度按 capabilities.search_steps_fields 对应参数字段推进\"",
        ])
    total = 0
    for key in fields:
        raw = search_params.get(key, "-")
        if raw not in ("-", None, ""):
            try:
                total += int(raw)
            except (TypeError, ValueError):
                pass
        lines.append(f"echo \"  {key} = {raw}\"")
    if total:
        lines.append(f"echo \"  总步数 = {total}\"")
    lines.append("")
    return "\n".join(lines)
