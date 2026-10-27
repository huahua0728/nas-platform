# -*- coding: utf-8 -*-
"""NAS 任务 SSE 实时推送(替代固定间隔轮询)"""
import json
import time

import jwt
from django.http import StreamingHttpResponse
from django.utils import timezone

from application import settings
from nas.models import NasTask
from nas.serializers import NasTaskSerializer

# 与前端 rowRefresh.LIST_ROW_PATCH_KEYS 对齐, 并补充列表/工作台展示字段
TASK_STREAM_FIELDS = (
    "id",
    "task_name",
    "status",
    "status_label",
    "current_phase",
    "current_epoch",
    "total_epochs",
    "phase_total_epochs",
    "progress",
    "search_acc",
    "eval_acc",
    "error_msg",
    "error_msg_display",
    "error_log_tail",
    "celery_task_id",
    "has_genotype",
    "has_search_result",
    "supports_retrain",
    "started_time",
    "finished_time",
    "algorithm_name",
    "algorithm_code",
    "dataset_name",
    "create_datetime",
)

MAX_TICKS = 900  # 约 30 分钟 (2s * 900)
POLL_INTERVAL = 2.0
IDLE_CLOSE_TICKS = 8  # 无活动任务时约 16s 后关闭连接, 由前端重连


def _parse_watch_ids(raw: str):
    if not raw:
        return []
    ids = []
    for part in str(raw).split(","):
        part = part.strip()
        if not part:
            continue
        try:
            ids.append(int(part))
        except ValueError:
            continue
    return ids


def _task_patch(task, request):
    data = NasTaskSerializer(task, context={"request": request}).data
    return {key: data.get(key) for key in TASK_STREAM_FIELDS if key in data}


def _build_stats():
    qs = NasTask.objects.all()
    return {
        "running": qs.filter(status="running").count(),
        "pending": qs.filter(status="pending").count(),
    }


def _build_dashboard_extras(request):
    today_start = timezone.now().replace(hour=0, minute=0, second=0, microsecond=0)
    qs = NasTask.objects.all()
    finished_qs = qs.filter(status__in=("success", "failed"))
    finished_count = finished_qs.count()
    success_count = finished_qs.filter(status="success").count()
    active_qs = (
        qs.filter(status__in=("pending", "running"))
        .select_related("algorithm", "dataset")
        .prefetch_related("result")
        .order_by("-create_datetime")[:6]
    )
    return {
        "stats": {
            "total": qs.count(),
            "running": qs.filter(status="running").count(),
            "pending": qs.filter(status="pending").count(),
            "today_completed": qs.filter(status="success", finished_time__gte=today_start).count(),
            "today_failed": qs.filter(status="failed", finished_time__gte=today_start).count(),
            "success_rate": round(success_count / finished_count * 100, 1) if finished_count else None,
        },
        "active_tasks": NasTaskSerializer(active_qs, many=True, context={"request": request}).data,
    }


def _query_tasks(watch_ids):
    base = NasTask.objects.select_related("algorithm", "dataset").prefetch_related("result")
    if watch_ids:
        return base.filter(id__in=watch_ids).order_by("id")
    return base.filter(status__in=("pending", "running")).order_by("-create_datetime")


def _build_payload(request, scope, watch_ids):
    tasks_qs = _query_tasks(watch_ids)
    tasks = [_task_patch(task, request) for task in tasks_qs]
    active_ids = list(
        NasTask.objects.filter(status__in=("pending", "running")).values_list("id", flat=True)
    )
    payload = {
        "type": "update",
        "scope": scope,
        "active_count": len(active_ids),
        "active_ids": active_ids,
        "tasks": tasks,
        "stats": _build_stats(),
    }
    if scope == "dashboard":
        payload["dashboard"] = _build_dashboard_extras(request)
    return payload


def _authenticate(request):
    token = request.GET.get("token") or request.headers.get("Authorization", "").replace("Bearer ", "")
    if not token:
        return None, "缺少 token"
    try:
        decoded = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
    except Exception:
        return None, "token 无效"
    user_id = decoded.get("user_id")
    if not user_id:
        return None, "token 无效"
    return user_id, None


def nas_task_stream(request):
    """SSE: 推送活动任务进度变更; ?token=&scope=list|dashboard&task_ids=1,2"""
    _, err = _authenticate(request)
    if err:
        return StreamingHttpResponse(
            f"event: error\ndata: {json.dumps({'message': err})}\n\n",
            content_type="text/event-stream",
            status=401,
        )

    scope = (request.GET.get("scope") or "list").strip().lower()
    if scope not in ("list", "dashboard", "detail"):
        scope = "list"
    watch_ids = _parse_watch_ids(request.GET.get("task_ids", ""))
    if scope == "detail" and not watch_ids:
        return StreamingHttpResponse(
            f"event: error\ndata: {json.dumps({'message': 'detail 模式需要 task_ids'})}\n\n",
            content_type="text/event-stream",
            status=400,
        )

    def event_stream():
        last_sig = None
        idle_ticks = 0
        for _ in range(MAX_TICKS):
            payload = _build_payload(request, scope, watch_ids)
            sig = json.dumps(payload, sort_keys=True, default=str)
            has_active = payload["active_count"] > 0 or (watch_ids and any(
                t.get("status") in ("pending", "running") for t in payload["tasks"]
            ))

            if sig != last_sig:
                yield f"event: update\ndata: {json.dumps(payload, default=str)}\n\n"
                last_sig = sig
                idle_ticks = 0
            else:
                yield "event: heartbeat\ndata: {}\n\n"

            if not has_active and scope != "detail":
                idle_ticks += 1
                if idle_ticks >= IDLE_CLOSE_TICKS:
                    yield "event: close\ndata: {\"reason\":\"idle\"}\n\n"
                    break
            else:
                idle_ticks = 0

            time.sleep(POLL_INTERVAL)

    response = StreamingHttpResponse(event_stream(), content_type="text/event-stream")
    response["Cache-Control"] = "no-cache"
    response["X-Accel-Buffering"] = "no"
    return response
