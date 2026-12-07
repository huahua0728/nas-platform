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
import shutil
import threading
import time
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

logger = logging.getLogger(__name__)

# 心跳超时下限(分钟): 长轮次任务会按 params 动态放大, 见 resolve_task_heartbeat_timeout_minutes
NAS_HEARTBEAT_TIMEOUT = getattr(settings, "NAS_HEARTBEAT_TIMEOUT", 10)
# Worker已不在跑、但库里仍是running: 心跳超过该分钟数即标失败(须小于单任务动态心跳超时)。
NAS_ORPHAN_TIMEOUT = getattr(settings, "NAS_ORPHAN_TIMEOUT", 8)
NAS_HEARTBEAT_TIMEOUT_MAX = getattr(settings, "NAS_HEARTBEAT_TIMEOUT_MAX", 120)


def _int_param(params, key, default=0):
    raw = (params or {}).get(key)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except (TypeError, ValueError):
        return default


def resolve_task_heartbeat_timeout_minutes(task, *, phase=None):
    """
    按单轮训练规模估算心跳超时(分钟), 避免 CPU 上大 batch/大网络单 epoch 被僵尸恢复误杀。
    """
    base = int(NAS_HEARTBEAT_TIMEOUT)
    params = dict(task.params or {})
    active_phase = phase or task.current_phase or "search"
    if active_phase == "retrain":
        params.update(task.retrain_params or {})
    mb = _int_param(params, "max_batches", 0)
    vb = _int_param(params, "valid_max_batches", mb if mb else 0)
    tb = max(_int_param(params, "train_batches_per_step", 4), 1)
    layers = max(_int_param(params, "layers", 4), 2)
    if mb <= 0 and vb <= 0:
        per_epoch_min = 45
    else:
        batch_cost_s = 6 + max(0, layers - 4)
        est_sec = (mb + vb + tb) * batch_cost_s * 2.5
        per_epoch_min = max(12, int(est_sec / 60) + 3)
    return min(int(NAS_HEARTBEAT_TIMEOUT_MAX), max(base, per_epoch_min))


def resolve_task_orphan_timeout_minutes(task):
    """孤儿任务判定阈值: 略小于动态心跳超时, 且不低于 NAS_ORPHAN_TIMEOUT"""
    hb = resolve_task_heartbeat_timeout_minutes(task)
    return max(int(NAS_ORPHAN_TIMEOUT), hb - 2)
CELERY_WORKER_CMD = "celery -A application worker -l info --pool=solo --concurrency=1"


def _redis_available():
    """探测Celery broker(Redis)是否可用, 1秒超时快速失败, 避免阻塞提交请求"""
    try:
        import redis

        url = f"{settings.REDIS_URL}/{getattr(settings, 'CELERY_BROKER_DB', 2)}"
        client = redis.Redis.from_url(url, socket_connect_timeout=1, socket_timeout=1)
        return bool(client.ping())
    except Exception:
        return False


def _resolve_celery_queue(task):
    """任务 params 可指定 celery_queue, 用于 GPU/CPU 分队列"""
    params = task.params or {}
    if task.current_phase == "retrain":
        params = {**(task.params or {}), **(task.retrain_params or {})}
    queue = (params.get("celery_queue") or "").strip()
    if queue:
        return queue
    return getattr(settings, "NAS_DEFAULT_CELERY_QUEUE", "celery")


def _collect_device_info():
    """探测 PyTorch 可用设备与显存, 供 Worker 状态/健康检查"""
    info = {"installed": False}
    try:
        import torch

        info["installed"] = True
        info["version"] = torch.__version__
        info["cuda_available"] = bool(torch.cuda.is_available())
        info["mps_available"] = bool(getattr(torch.backends, "mps", None) and torch.backends.mps.is_available())
        if torch.cuda.is_available():
            info["device_type"] = "cuda"
            info["device_count"] = torch.cuda.device_count()
            info["gpu"] = torch.cuda.get_device_name(0)
            try:
                free, total = torch.cuda.mem_get_info(0)
                info["gpu_memory_free_gb"] = round(free / (1024 ** 3), 2)
                info["gpu_memory_total_gb"] = round(total / (1024 ** 3), 2)
            except Exception:
                pass
        elif info["mps_available"]:
            info["device_type"] = "mps"
        else:
            info["device_type"] = "cpu"
    except Exception:
        pass
    return info


def read_task_log_tail(task, lines=30):
    """读取任务日志末尾 N 行, 失败任务排障用"""
    path = task.log_path if task and task.log_path else None
    if not path or not os.path.isfile(path):
        path = get_task_log_path(task.id) if task else None
    if not path or not os.path.isfile(path):
        return ""
    try:
        with open(path, encoding="utf-8", errors="replace") as fp:
            content = fp.read()
        tail_lines = content.strip().splitlines()[-lines:]
        return "\n".join(tail_lines)
    except Exception:
        return ""


def dispatch_task(task):
    """
    分发任务执行, 返回执行方式 "celery" | "thread"
    Celery: 任务写入Redis队列由worker进程执行, Web重启不影响训练
    线程: 无Redis时的降级方案, 与Web同进程(重启会中断训练, 由僵尸恢复兜底)
    """
    if _redis_available():
        try:
            from nas.tasks import run_nas_task

            queue = _resolve_celery_queue(task)
            # retry=False: broker异常时快速失败进入降级, 不阻塞请求
            result = run_nas_task.apply_async(args=(task.id,), queue=queue, retry=False)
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


def revoke_celery_task(celery_task_id):
    """从队列撤回尚未执行的Celery任务; 失败只记日志, 不阻断取消(execute入口会再拦一次)"""
    if not celery_task_id:
        return
    try:
        from application.celery import app

        app.control.revoke(celery_task_id, terminate=False)
    except Exception as e:
        logger.warning("撤销Celery任务失败(%s): %s", celery_task_id, e)


def mark_task_running(task_id, phase):
    """
    将任务切入running。仅 pending/running 可更新, 返回更新行数。
    排队中已取消时 Worker 领到消息也不会把任务救活。
    """
    from nas.models import NasTask
    from nas.reproducibility import capture_env_snapshot

    task = NasTask.objects.filter(id=task_id).select_related("algorithm", "dataset").first()
    env_snapshot = capture_env_snapshot(task, phase) if task else {}
    return NasTask.objects.filter(id=task_id, status__in=["pending", "running"]).update(
        status="running",
        current_phase=phase,
        started_time=timezone.now(),
        last_heartbeat_time=timezone.now(),
        progress=0,
        error_msg=None,
        env_snapshot=env_snapshot,
    )


def _celery_busy_ids():
    """当前 Worker 正在执行/已预取的 NAS 任务 id 与 celery_task_id; inspect 失败返回 None"""
    try:
        from application.celery import app

        insp = app.control.inspect(timeout=0.8)
        buckets = [insp.active(), insp.reserved(), insp.scheduled()]
    except Exception:
        return None
    if all(item is None for item in buckets):
        return None
    busy = set()
    for bucket in buckets:
        for items in (bucket or {}).values():
            for item in items or []:
                cid = item.get("id")
                if cid:
                    busy.add(str(cid))
                args = item.get("args") or []
                if args:
                    try:
                        busy.add(int(args[0]))
                    except (TypeError, ValueError):
                        pass
    return busy


def recover_orphan_running_tasks():
    """
    Worker 已不在跑该任务(inspect 空), 但库里仍是 running: 标失败, 避免轮次永远 0/N
    inspect 失败时不处理, 避免误杀正在训练的任务
    """
    from nas.models import NasTask

    if not _redis_available():
        return 0
    busy = _celery_busy_ids()
    if busy is None:
        return 0
    now = timezone.now()
    orphans = list(NasTask.objects.filter(status="running"))
    orphans = [
        task for task in orphans
        if (task.last_heartbeat_time or task.started_time)
        and (task.last_heartbeat_time or task.started_time)
        < now - timedelta(minutes=resolve_task_orphan_timeout_minutes(task))
    ]
    ids = []
    for task in orphans:
        if task.celery_task_id and str(task.celery_task_id) in busy:
            continue
        if task.id in busy:
            continue
        ids.append(task.id)
    if not ids:
        return 0
    count = NasTask.objects.filter(id__in=ids, status="running").update(
        status="failed",
        error_msg="训练进程已退出, 但任务仍停在运行中(常见于默认 prefork Worker 子进程异常)。"
        f"请用「{CELERY_WORKER_CMD}」重启 Worker 后重新提交。",
        finished_time=timezone.now(),
    )
    if count:
        logger.info("NAS孤儿任务恢复: 已标记 %s 个无 Worker 的 running 任务为失败", count)
    return count


_WORKER_PING_CACHE = {"at": 0.0, "count": 0}
_WORKER_PING_TTL = 8


def _cached_worker_count():
    """inspect ping 在 solo 训练时很慢, 短缓存避免任务页每4秒打穿超时"""
    now = time.monotonic()
    if now - _WORKER_PING_CACHE["at"] < _WORKER_PING_TTL:
        return _WORKER_PING_CACHE["count"]
    try:
        from application.celery import app

        ping = app.control.inspect(timeout=0.5).ping() or {}
        count = len(ping)
    except Exception:
        count = 0
    _WORKER_PING_CACHE["at"] = now
    _WORKER_PING_CACHE["count"] = count
    return count


def get_worker_status():
    """
    探测训练执行环境, 供任务页提示「排队是在等 Worker 还是已经在跑」
    Redis 通但无 Worker: 任务会一直 pending; 无 Redis: 走 Web 进程线程
    solo 池训练时无法响应 inspect ping, 不能据此判定 Worker 离线
    """
    try:
        recover_zombie_tasks()
    except Exception:
        pass

    pending = 0
    running = 0
    recent_running = 0
    try:
        from nas.models import NasTask

        pending = NasTask.objects.filter(status="pending").count()
        running = NasTask.objects.filter(status="running").count()
        recent_hb = timezone.now() - timedelta(minutes=NAS_ORPHAN_TIMEOUT)
        recent_running = NasTask.objects.filter(
            status="running", last_heartbeat_time__gte=recent_hb
        ).count()
    except Exception:
        pending = 0
        running = 0
        recent_running = 0

    # 只在有心跳已断的 running 任务时才 inspect; 每次探测都 inspect 会把接口拖过 5 秒
    if running > recent_running:
        try:
            recover_orphan_running_tasks()
        except Exception:
            pass

    redis_ok = _redis_available()
    worker_count = 0
    queued = 0
    if redis_ok:
        if recent_running > 0:
            worker_count = 1
        else:
            worker_count = _cached_worker_count()
        try:
            import redis as redis_lib
            from django.conf import settings

            url = f"{settings.REDIS_URL}/{getattr(settings, 'CELERY_BROKER_DB', 2)}"
            client = redis_lib.Redis.from_url(url, socket_connect_timeout=1, socket_timeout=1)
            queued = int(client.llen("celery") or 0)
        except Exception:
            queued = 0

    if redis_ok and worker_count == 0 and recent_running == 0:
        mode, hint, level = (
            "celery",
            "Redis 已连接, 但未检测到 Celery Worker。提交后会一直排队。"
            f"请另开终端执行: {CELERY_WORKER_CMD}",
            "warning",
        )
    elif redis_ok:
        mode, hint, level = "celery", "", "success"
        if running:
            hint = f"Worker 在线, {running} 个任务训练中。"
            if pending or queued:
                hint += f" 另有排队 {pending} 个, 队列约 {queued} 条。"
        elif queued or pending:
            hint = f"Worker 在线, 队列约 {queued} 条, 排队中任务 {pending} 个"
            level = "info"
    else:
        mode, hint, level = (
            "thread",
            "未连接 Redis, 任务在网站进程的后台线程中执行; 重启后端会中断训练。",
            "info",
        )

    device = _collect_device_info()
    return {
        "redis": redis_ok,
        "mode": mode,
        "worker_online": worker_count > 0 or recent_running > 0 or (not redis_ok),
        "worker_count": worker_count,
        "queued": queued,
        "pending": pending,
        "running": running,
        "hint": hint,
        "level": level,
        "device": device,
        "default_queue": getattr(settings, "NAS_DEFAULT_CELERY_QUEUE", "celery"),
        "celery_worker_cmd": CELERY_WORKER_CMD,
    }


def get_platform_health():
    """平台健康检查: Worker/Redis/磁盘/PyTorch, 供运维页与开源演示"""
    status = get_worker_status()
    logs_root = os.path.join(settings.LOGS_FILE, TASK_LOG_SUBDIR)
    os.makedirs(logs_root, exist_ok=True)
    try:
        usage = shutil.disk_usage(settings.BASE_DIR)
        disk_free_gb = round(usage.free / (1024 ** 3), 2)
    except Exception:
        disk_free_gb = None

    torch_info = _collect_device_info()

    status.update({
        "disk_free_gb": disk_free_gb,
        "logs_dir": logs_root,
        "pytorch": torch_info,
        "tensorboard_root": os.path.join(logs_root, "tensorboard"),
        "celery_worker_cmd": CELERY_WORKER_CMD,
        "gpu_worker_cmd": (
            f"celery -A application worker -l info --pool=solo --concurrency=1 "
            f"-Q {getattr(settings, 'NAS_GPU_CELERY_QUEUE', 'nas_gpu')}"
        ),
    })
    return status


def recover_zombie_tasks():
    """
    僵尸任务恢复: 将心跳超时的running任务标记为失败
    - 有心跳记录: 以最后心跳时间判断
    - 无心跳记录(历史任务/刚启动即崩溃): 以开始时间兜底判断
    存活任务因持续上报心跳不会被误杀, 多worker/多Web进程场景安全
    返回处理数量
    """
    from nas.models import NasTask

    now = timezone.now()
    running = NasTask.objects.filter(status="running")
    count = 0
    for task in running:
        timeout_min = resolve_task_heartbeat_timeout_minutes(task)
        threshold = now - timedelta(minutes=timeout_min)
        hb = task.last_heartbeat_time
        if hb is None:
            hb = task.started_time
        if hb is None or hb >= threshold:
            continue
        updated = NasTask.objects.filter(id=task.id, status="running").update(
            status="failed",
            error_msg=(
                f"任务心跳超时{timeout_min}分钟(服务可能重启或进程异常退出), 已自动标记失败, 可重新提交。"
                f"请确认 Worker 使用: {CELERY_WORKER_CMD}"
            ),
            finished_time=now,
        )
        count += updated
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
