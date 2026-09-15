# -*- coding: utf-8 -*-
"""新算法脚手架: 生成 runner.py 与测试模板, 供 management command 与 API 共用"""
import os

from django.conf import settings

DEFAULT_PARAMS_SCHEMA = {
    "epochs": {"label": "轮次", "type": "number", "default": 10, "min": 1},
}
DEFAULT_DEFAULT_PARAMS = {"epochs": 10}
DEFAULT_CAPABILITIES = {
    "phases": ["search"],
    "features": ["training_curves"],
}

RUNNER_TEMPLATE = '''# -*- coding: utf-8 -*-
"""
{title} 算法 Runner (脚手架)

【你需要改什么】
  1. run() 里的「用户实现区」: 数据加载、模型构建、搜索训练循环、保存 NasResult
  2. (可选) run_retrain(): 搜索完成后按固定架构重训评估
  3. (可选) render_artifacts(): 生成架构图等可视化文件

【平台已帮你做好】
  任务加载、日志、进度/曲线回写、取消检测、失败审计 — 见 nas/algorithms/runner_base.py

详细契约: nas/algorithms/protocol.py  |  接入文档: docs/add-algorithm.md
参考实现: nas/algorithms/darts/runner.py
"""
import logging

from nas.algorithms.protocol import TaskCancelled
from nas.algorithms.runner_base import (
    begin_phase,
    cleanup_phase,
    load_task,
    make_callbacks,
    mark_cancelled,
    mark_success,
    record_phase_exception,
    setup_phase_logger,
    task_runnable,
)
from nas.models import NasResult

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# (可选) 若算法支持架构可视化, 实现此函数后平台会自动显示「生成架构图」按钮
# 返回值示例: {{"arch_image": "nas_results/123/arch.png"}}  (相对 media 目录的路径)
# ---------------------------------------------------------------------------
# def render_artifacts(task_id, result):
#     return {{}}


def run(task_id):
    """架构搜索阶段 — 平台调度入口, 用户在此接入自己的 NAS 搜索逻辑"""
    task = load_task(task_id)
    if not task_runnable(task):
        return

    task_logger = setup_phase_logger(task_id)
    callbacks = None

    try:
        if not begin_phase(task_id, "search"):
            task_logger.info("任务已取消, 跳过搜索")
            return

        params = task.params or {{}}
        total_epochs = int(task.total_epochs or params.get("epochs", 1))
        callbacks = make_callbacks(task_id, total_epochs, task_logger, "search", params=params)

        task_logger.info("搜索开始 | 算法=%s | 数据集=%s | 轮次=%s", task.algorithm.name, task.dataset.name, total_epochs)
        task_logger.info("任务参数: %s", params)

        # ===================================================================
        # 【用户实现区 — 架构搜索】请替换下方占位循环为真实训练代码
        #
        # 步骤 1: 加载数据 (推荐用公共数据集层, 勿在算法内重复注册 CIFAR/MNIST)
        #   from nas.datasets import get_search_loaders
        #   train_loader, valid_loader, in_channels = get_search_loaders(task.dataset, params)
        #
        # 步骤 2: 构建你的搜索模型 / 控制器 / 超网 (PyTorch nn.Module 等)
        #   model = build_my_search_model(in_channels, num_classes=task.dataset.num_classes, params=params)
        #   optimizer = ...
        #
        # 步骤 3: 训练循环 — 每轮必须调用 callbacks, 否则前端曲线与进度不会更新
        #   for epoch in range(1, total_epochs + 1):
        #       callbacks.on_epoch_start(epoch)          # 可选: 标记轮次开始
        #       if callbacks.is_cancelled():           # 必须: 支持用户取消
        #           raise TaskCancelled("任务已被取消")
        #       train_loss, train_acc = train_one_epoch(model, train_loader, ...)
        #       val_loss, val_acc = validate(model, valid_loader, ...)
        #       callbacks.on_epoch(epoch, {{
        #           "train_loss": train_loss,
        #           "train_acc": train_acc,             # 百分比, 如 85.3
        #           "val_loss": val_loss,
        #           "val_acc": val_acc,
        #           "extra": {{"lr": 0.025}},           # 可选: 写入日志/扩展图表
        #       }})
        #
        # 步骤 4: 搜索结束, 得到最终架构描述 (字符串 / dict / 自定义结构)
        #   best_arch = derive_architecture(model)
        # ===================================================================

        best_acc = 0.0
        best_epoch = total_epochs
        best_arch_summary = "请替换为架构或结果的简短文字描述"
        best_arch_payload = {{}}  # 可选: 结构化 JSON, 供后续重训或前端展示

        for epoch in range(1, total_epochs + 1):
            if callbacks.is_cancelled():
                raise TaskCancelled("任务已被取消")
            # --- 占位: 删除此循环, 换成上面的真实 train/validate ---
            callbacks.on_epoch(epoch, {{
                "train_loss": 0.0,
                "train_acc": 0.0,
                "val_loss": 0.0,
                "val_acc": 0.0,
            }})

        # ===================================================================
        # 【用户实现区 — 保存搜索结果】写入 NasResult, 任务详情页据此展示
        #
        # 必填-ish: best_acc / best_epoch
        # 通用算法: result_summary(人类可读) + result_payload(JSON)
        # 若与 DARTS 类似有 genotype: 还可写 genotype / genotype_text 字段
        # ===================================================================
        NasResult.objects.update_or_create(
            task_id=task_id,
            defaults={{
                "result_summary": best_arch_summary,
                "result_payload": best_arch_payload,
                "best_acc": best_acc,
                "best_epoch": best_epoch,
            }},
        )
        mark_success(task_id)
        task_logger.info("搜索完成")
    except TaskCancelled:
        mark_cancelled(task_id, task_logger)
    except Exception as e:
        record_phase_exception(task_id, task, "search", e, task_logger)
    finally:
        cleanup_phase(task_id, callbacks)


def run_retrain(task_id):
    """
    (可选) 重训评估阶段 — 实现此函数后, 平台会自动显示「重训」按钮

    典型流程:
      1. 从 NasResult 读取搜索得到的架构 (result_payload / genotype)
      2. from nas.datasets import get_eval_loaders  # 全训练集 + 测试集
      3. 按固定架构从头训练, 每轮 callbacks.on_epoch(..., phase 由 TaskCallbacks 构造时传入 "retrain")
      4. 更新 NasResult.eval_best_acc / eval_best_epoch / params_m / flops_m 等
    """
    raise NotImplementedError("若需要重训: 参考 darts/runner.py 的 run_retrain, 并删除本行")
'''

TEST_TEMPLATE = '''# -*- coding: utf-8 -*-
"""{code} 算法单元测试(脚手架)"""
from django.test import SimpleTestCase

from nas.algorithms.capabilities import normalize_capabilities


class {class_name}CapabilitiesTest(SimpleTestCase):
    def test_default_capabilities_shape(self):
        caps = normalize_capabilities({{
            "phases": ["search"],
            "features": ["training_curves"],
        }})
        self.assertIn("search", caps["phases"])
        self.assertIn("training_curves", caps["features"])
'''


def normalize_algorithm_code(code):
    """规范化算法标识: 小写、连字符转下划线"""
    return (code or "").strip().lower().replace("-", "_")


def default_entry(code):
    return f"nas.algorithms.{code}.runner"


def algorithms_base_dir():
    return os.path.join(settings.BASE_DIR, "plugins", "nas", "algorithms")


def scaffold_algorithm(code, name="", force=False):
    """
    生成 runner.py 与测试模板。
    返回 dict 供 API 展示创建结果与下一步指引。
    """
    code = normalize_algorithm_code(code)
    if not code.isidentifier():
        raise ValueError(f"无效算法标识: {code}")

    display_name = (name or code).strip() or code.upper()
    base = os.path.join(algorithms_base_dir(), code)
    runner_path = os.path.join(base, "runner.py")
    init_path = os.path.join(base, "__init__.py")
    test_path = os.path.join(settings.BASE_DIR, "plugins", "nas", f"tests_scaffold_{code}.py")

    if os.path.exists(runner_path) and not force:
        return {
            "code": code,
            "name": display_name,
            "runner_path": runner_path,
            "test_path": test_path,
            "created_runner": False,
            "created_test": False,
            "skipped_runner": True,
            "entry": default_entry(code),
        }

    os.makedirs(base, exist_ok=True)
    if not os.path.exists(init_path):
        with open(init_path, "w", encoding="utf-8") as fp:
            fp.write("")

    with open(runner_path, "w", encoding="utf-8") as fp:
        fp.write(RUNNER_TEMPLATE.format(title=display_name))

    created_test = False
    if not os.path.exists(test_path):
        class_name = "".join(part.capitalize() for part in code.split("_"))
        with open(test_path, "w", encoding="utf-8") as fp:
            fp.write(TEST_TEMPLATE.format(code=code, class_name=class_name))
        created_test = True

    return {
        "code": code,
        "name": display_name,
        "runner_path": runner_path,
        "test_path": test_path,
        "created_runner": True,
        "created_test": created_test,
        "skipped_runner": False,
        "entry": default_entry(code),
    }


def build_scaffold_next_steps(scaffold_result, runner_loaded):
    """生成创建算法后的用户指引"""
    runner_rel = scaffold_result.get("runner_path", "")
    if runner_rel:
        runner_rel = runner_rel.replace("\\", "/")
        if "/plugins/nas/" in runner_rel:
            runner_rel = "backend/plugins/nas/" + runner_rel.split("/plugins/nas/", 1)[1]

    steps = []
    if scaffold_result.get("created_runner"):
        steps.append(f"已自动生成 runner 脚手架: {runner_rel}")
    elif scaffold_result.get("skipped_runner"):
        steps.append(f"runner 已存在, 未覆盖: {runner_rel}")

    steps.append("请编辑 runner.py 中「用户实现区」, 替换占位训练循环为真实逻辑")
    steps.append("完成后可直接创建训练任务")
    if runner_loaded:
        steps.append("runner 模块已通过加载校验, 可提交任务")
    else:
        steps.append("runner 模块暂未加载成功, 请检查 entry 路径与 runner.py 语法")
    steps.append("修改 runner 代码后, 开发环境 Celery Worker 会自动重载; 生产环境需手动重启 Worker")
    return steps
