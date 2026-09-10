# -*- coding: utf-8 -*-
"""
NAS算法调度: 按算法标识(code)分发到对应算法实现
新增算法时在此注册, 每个算法需实现 run(task_id) 入口
"""
from django.db import close_old_connections

from nas.models import NasTask

# 算法标识 -> 算法运行模块(延迟导入, 避免启动时加载torch)
ALGORITHM_MODULES = {
    "darts": "nas.algorithms.darts.runner",
}


def execute(task_id):
    """
    任务执行总入口(在后台线程/Celery中调用)
    1. 刷新数据库连接(子线程连接可能失效)
    2. 按算法code找到对应模块并执行 run(task_id)
    """
    close_old_connections()
    try:
        task = NasTask.objects.select_related("algorithm", "dataset").get(id=task_id)
    except NasTask.DoesNotExist:
        return

    if task.status == "cancelled":
        return

    module_path = ALGORITHM_MODULES.get(task.algorithm.code)
    if not module_path:
        NasTask.objects.filter(id=task_id).update(
            status="failed", error_msg=f"算法 [{task.algorithm.code}] 尚未实现"
        )
        return

    import importlib

    module = importlib.import_module(module_path)
    # 按当前阶段分发: search=架构搜索 retrain=重训评估
    if task.current_phase == "retrain":
        module.run_retrain(task_id)
    else:
        module.run(task_id)
