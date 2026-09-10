# -*- coding: utf-8 -*-
"""
NAS算法平台-Celery异步任务
训练在独立worker进程执行, 与Web进程解耦, 启动方式:
    celery -A application worker -l info --pool=solo --concurrency=1
任务由 autodiscover_tasks 自动发现(nas 已注册到 INSTALLED_APPS)
"""
import logging

from celery.signals import worker_ready

from application.celery import app

logger = logging.getLogger(__name__)


@app.task(bind=True, name="nas.run_task", acks_late=True, reject_on_worker_lost=True)
def run_nas_task(self, task_id):
    """Celery训练任务入口: 复用统一的算法调度, 并记录Celery任务ID
    acks_late: Worker崩溃后任务回队列, 避免库里仍是running、队列已空
    """
    from nas.algorithms import execute
    from nas.models import NasTask

    NasTask.objects.filter(id=task_id).update(celery_task_id=self.request.id)
    execute(task_id)


@worker_ready.connect
def _recover_zombies_on_worker_start(**kwargs):
    """worker启动/重启时清理心跳超时的僵尸任务(上次进程崩溃遗留)"""
    try:
        from nas.services import recover_zombie_tasks

        recover_zombie_tasks()
    except Exception as e:
        logger.warning("NAS僵尸任务恢复失败: %s", e)
