# -*- coding: utf-8 -*-
"""
NAS算法平台-插件配置
注册 app 与路由到主工程
"""
from application import settings

# ================================================= #
# ***************** 插件配置区开始 *******************
# ================================================= #
# 路由配置
plugins_url_patterns = [
    {"re_path": r"api/nas/", "include": "nas.urls"},
]
# app 配置
apps = ["nas"]
# ================================================= #
# ******************* 插件配置区结束 *****************
# ================================================= #
# 注册路由
settings.PLUGINS_URL_PATTERNS += plugins_url_patterns
# 注册app
settings.INSTALLED_APPS += [app for app in apps if app not in settings.INSTALLED_APPS]

# PyTorch 训练必须用单进程 Worker。默认 prefork 会按 CPU 核数拉十几个子进程,
# 子进程异常退出后任务停在 running、轮次一直 0/N, Celery 队列里却已经空了。
if not hasattr(settings, "CELERY_WORKER_POOL"):
    settings.CELERY_WORKER_POOL = "solo"
if not hasattr(settings, "CELERY_WORKER_CONCURRENCY"):
    settings.CELERY_WORKER_CONCURRENCY = 1
if not hasattr(settings, "CELERY_WORKER_PREFETCH_MULTIPLIER"):
    settings.CELERY_WORKER_PREFETCH_MULTIPLIER = 1
