# -*- coding: utf-8 -*-
import logging

from django.apps import AppConfig

logger = logging.getLogger(__name__)


class NasConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "nas"
    verbose_name = "NAS算法平台"

    def ready(self):
        # 服务启动时清理心跳超时的僵尸任务(上次异常退出遗留)
        # 迁移/初始化阶段表可能不存在, 忽略异常保证启动不受影响
        try:
            from nas.services import recover_zombie_tasks

            recover_zombie_tasks()
        except Exception as e:
            logger.debug("NAS僵尸任务恢复跳过: %s", e)
