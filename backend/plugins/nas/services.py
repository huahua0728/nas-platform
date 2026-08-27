# -*- coding: utf-8 -*-
"""
NAS算法平台-任务调度与僵尸任务恢复
1. dispatch_task: 优先Celery异步执行(独立worker进程, Web重启不丢任务);
   broker不可用(如本地未装Redis)时自动降级为后台线程, 保证开箱即用
2. recover_zombie_tasks: 心跳超时的running任务标记为失败, 用户可重新提交
3. setup_task_logger/close_task_logger: 每任务独立日志文件, 供前端实时查看训练过程
"""
import logging
import os
import threading
from datetime import timedelta

from django.conf import settings
from django.db.models import Q
from django.utils import timezone

logger = logging.getLogger(__name__)

# 心跳超时时间(分钟): 训练循环每5个batch上报一次心跳, 10分钟足够覆盖单轮评估耗时
NAS_HEARTBEAT_TIMEOUT = getattr(settings, "NAS_HEARTBEAT_TIMEOUT", 10)


def _redis_available():
    """探测Celery broker(Redis)是否可用, 1秒超时快速失败, 避免阻塞提交请求"""
    try:
        import redis

        url = f"{settings.REDIS_URL}/{getattr(settings, 'CELERY_BROKER_DB', 2)}"
        client = redis.Redis.from_url(url, socket_connect_timeout=1, socket_timeout=1)
        return bool(client.ping())
    except Exception:
        return False


def dispatch_task(task):
    """
    分发任务执行, 返回执行方式 "celery" | "thread"
    Celery: 任务写入Redis队列由worker进程执行, Web重启不影响训练
    线程: 无Redis时的降级方案, 与Web同进程(重启会中断训练, 由僵尸恢复兜底)
    """
    if _redis_available():
        try:
            from nas.tasks import run_nas_task

            # retry=False: broker异常时快速失败进入降级, 不阻塞请求
            result = run_nas_task.apply_async(args=(task.id,), retry=False)
            from nas.models import NasTask

            NasTask.objects.filter(id=task.id).update(celery_task_id=result.id)
            return "celery"
        except Exception as e:
            logger.warning("NAS任务Celery分发失败(%s), 降级为后台线程执行", e)

    from nas.algorithms import execute
    from nas.models import NasTask

    NasTask.objects.filter(id=task.id).update(celery_task_id=None)
    threading.Thread(target=execute, args=(task.id,), daemon=True).start()
    return "thread"


def recover_zombie_tasks():
    """
    僵尸任务恢复: 将心跳超时的running任务标记为失败
    - 有心跳记录: 以最后心跳时间判断
    - 无心跳记录(历史任务/刚启动即崩溃): 以开始时间兜底判断
    存活任务因持续上报心跳不会被误杀, 多worker/多Web进程场景安全
    返回处理数量
    """
    from nas.models import NasTask

    threshold = timezone.now() - timedelta(minutes=NAS_HEARTBEAT_TIMEOUT)
    zombies = NasTask.objects.filter(status="running").filter(
        Q(last_heartbeat_time__lt=threshold)
        | Q(last_heartbeat_time__isnull=True, started_time__isnull=False, started_time__lt=threshold)
    )
    count = zombies.update(
        status="failed",
        error_msg=f"任务心跳超时{NAS_HEARTBEAT_TIMEOUT}分钟(服务可能重启或进程异常退出), 已自动标记失败, 可重新提交",
        finished_time=timezone.now(),
    )
    if count:
        logger.info("NAS僵尸任务恢复: 已标记 %s 个超时任务为失败", count)
    return count


# ============================================================
# 任务日志: 每任务一个文件, 供前端终端式实时查看训练过程
# ============================================================
TASK_LOG_SUBDIR = "nas"
_TASK_LOG_FORMAT = "[%(asctime)s] %(message)s"
_TASK_LOG_DATEFMT = "%Y-%m-%d %H:%M:%S"


def get_task_log_path(task_id):
    """任务日志文件路径: <BASE_DIR>/logs/nas/task_<id>.log"""
    log_dir = os.path.join(settings.LOGS_FILE, TASK_LOG_SUBDIR)
    os.makedirs(log_dir, exist_ok=True)
    return os.path.join(log_dir, f"task_{task_id}.log")


def setup_task_logger(task_id):
    """
    创建任务独立logger并写入单独日志文件, 返回 (logger, log_path)
    - propagate=False: 不向根logger冒泡, 避免与全局server.log重复
    - 幂等: 重复调用不叠加handler
    """
    log_path = get_task_log_path(task_id)
    task_logger = logging.getLogger(f"nas.task.{task_id}")
    task_logger.setLevel(logging.INFO)
    task_logger.propagate = False
    if not task_logger.handlers:
        handler = logging.FileHandler(log_path, mode="a", encoding="utf-8")
        handler.setFormatter(logging.Formatter(_TASK_LOG_FORMAT, datefmt=_TASK_LOG_DATEFMT))
        task_logger.addHandler(handler)
    return task_logger, log_path


def close_task_logger(task_id):
    """任务结束后关闭并移除handler, 避免文件句柄泄漏"""
    task_logger = logging.getLogger(f"nas.task.{task_id}")
    for handler in list(task_logger.handlers):
        handler.close()
        task_logger.removeHandler(handler)
