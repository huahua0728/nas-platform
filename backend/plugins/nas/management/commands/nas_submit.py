# -*- coding: utf-8 -*-
"""CLI 提交 NAS 任务: python manage.py nas_submit --task-id 1 --phase search"""
import json

from django.core.management.base import BaseCommand, CommandError

from nas.cli_actions import TaskActionError, create_task_from_config, submit_retrain, submit_search
from nas.models import NasTask


class Command(BaseCommand):
    help = "提交 NAS 任务(架构搜索或重训评估), 供脚本化实验与 CI 使用"

    def add_arguments(self, parser):
        parser.add_argument("--task-id", type=int, help="已有任务 ID")
        parser.add_argument(
            "--phase",
            choices=["search", "retrain"],
            default="search",
            help="提交阶段: search=架构搜索 retrain=重训评估",
        )
        parser.add_argument("--config", type=str, help="config.json 路径(与 --create 联用创建新任务)")
        parser.add_argument(
            "--create",
            action="store_true",
            help="从 --config 创建新任务后再提交(不指定 --task-id 时)",
        )
        parser.add_argument("--task-name", type=str, help="创建任务时的名称(可选)")
        parser.add_argument(
            "--retrain-params",
            type=str,
            help="重训参数 JSON 字符串或文件路径(.json)",
        )
        parser.add_argument(
            "--no-dispatch",
            action="store_true",
            help="仅重置任务状态, 不实际分发到 Worker(调试用)",
        )

    def handle(self, *args, **options):
        task_id = options.get("task_id")
        config_path = options.get("config")
        create = options.get("create")
        phase = options.get("phase")
        dispatch = not options.get("no_dispatch")

        task = None
        if create or (config_path and not task_id):
            if not config_path:
                raise CommandError("创建任务需指定 --config")
            with open(config_path, encoding="utf-8") as fp:
                config = json.load(fp)
            try:
                task = create_task_from_config(config, task_name=options.get("task_name"))
            except TaskActionError as exc:
                raise CommandError(str(exc)) from exc
            self.stdout.write(self.style.SUCCESS(f"已创建任务 #{task.id} {task.task_name}"))
        elif task_id:
            task = NasTask.objects.filter(id=task_id).select_related("algorithm", "dataset").first()
            if not task:
                raise CommandError(f"任务 #{task_id} 不存在")
        else:
            raise CommandError("请指定 --task-id 或 --create --config")

        retrain_params = None
        if phase == "retrain":
            raw = options.get("retrain_params")
            if raw:
                if raw.strip().startswith(("{", "[")):
                    retrain_params = json.loads(raw)
                else:
                    with open(raw, encoding="utf-8") as fp:
                        retrain_params = json.load(fp)

        try:
            if phase == "search":
                task, mode = submit_search(task, dispatch=dispatch)
            else:
                task, mode = submit_retrain(task, retrain_params=retrain_params, dispatch=dispatch)
        except TaskActionError as exc:
            raise CommandError(str(exc)) from exc

        msg = f"任务 #{task.id} 已提交 [{phase}]"
        if mode:
            msg += f", 执行方式: {mode}"
        elif not dispatch:
            msg += " (未分发)"
        self.stdout.write(self.style.SUCCESS(msg))
