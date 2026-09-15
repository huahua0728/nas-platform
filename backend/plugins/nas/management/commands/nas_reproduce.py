# -*- coding: utf-8 -*-
"""从导出 ZIP 复现 NAS 任务: python manage.py nas_reproduce --from-export task.zip"""
from django.core.management.base import BaseCommand, CommandError

from nas.cli_actions import TaskActionError, create_task_from_config, load_config_from_export_zip, submit_search


class Command(BaseCommand):
    help = "从导出结果包(config.json)创建并提交 NAS 任务, 用于论文复现与批量实验"

    def add_arguments(self, parser):
        parser.add_argument("--from-export", type=str, required=True, help="任务导出 ZIP 路径")
        parser.add_argument("--task-name", type=str, help="新任务名称(默认在原名称后加「复现」)")
        parser.add_argument(
            "--create-only",
            action="store_true",
            help="仅创建任务, 不提交搜索",
        )
        parser.add_argument(
            "--no-dispatch",
            action="store_true",
            help="重置状态但不分发到 Worker",
        )

    def handle(self, *args, **options):
        zip_path = options["from_export"]
        dispatch = not options.get("no_dispatch") and not options.get("create_only")

        try:
            config, folder = load_config_from_export_zip(zip_path)
        except TaskActionError as exc:
            raise CommandError(str(exc)) from exc

        task_name = options.get("task_name")
        if not task_name:
            base = config.get("task_name") or folder or "NAS任务"
            task_name = f"{base}-复现"

        try:
            task = create_task_from_config(config, task_name=task_name)
        except TaskActionError as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(self.style.SUCCESS(f"已创建任务 #{task.id} {task.task_name}"))

        if options.get("create_only"):
            self.stdout.write("(--create-only) 未提交搜索")
            return

        try:
            task, mode = submit_search(task, dispatch=dispatch)
        except TaskActionError as exc:
            raise CommandError(str(exc)) from exc

        msg = f"已提交架构搜索, 任务 #{task.id}"
        if mode:
            msg += f", 执行方式: {mode}"
        self.stdout.write(self.style.SUCCESS(msg))
        self.stdout.write(
            "搜索完成后可执行: python manage.py nas_submit --task-id "
            f"{task.id} --phase retrain"
        )
