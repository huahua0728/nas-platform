# -*- coding: utf-8 -*-
"""生成新算法脚手架: python manage.py nas_scaffold my_algo --name "My NAS" """
import textwrap

from django.core.management.base import BaseCommand, CommandError

from nas.scaffold import normalize_algorithm_code, scaffold_algorithm

MIGRATION_SNIPPET = '''
# 在 nas/migrations/ 新建迁移, RunPython 插入 NasAlgorithm:
# NasAlgorithm.objects.create(
#     code="{code}",
#     name="{name}",
#     entry="nas.algorithms.{code}.runner",
#     params_schema={{"epochs": {{"label": "轮次", "type": "number", "default": 10, "min": 1}}}},
#     default_params={{"epochs": 10}},
#     status=True,
# )
'''


class Command(BaseCommand):
    help = "生成新 NAS 算法目录 runner.py + 测试模板"

    def add_arguments(self, parser):
        parser.add_argument("code", help="算法标识, 如 random_search (小写/下划线)")
        parser.add_argument("--name", default="", help="算法显示名称")
        parser.add_argument("--force", action="store_true", help="覆盖已存在的 runner.py")

    def handle(self, *args, **options):
        code = normalize_algorithm_code(options["code"])
        if not code.isidentifier():
            raise CommandError(f"无效算法标识: {code}")

        name = options.get("name") or code.upper()
        try:
            result = scaffold_algorithm(code, name, force=options.get("force"))
        except ValueError as exc:
            raise CommandError(str(exc)) from exc

        self.stdout.write(self.style.SUCCESS(f"已生成: {result['runner_path']}"))
        self.stdout.write(f"测试模板: {result['test_path']}")
        self.stdout.write(textwrap.dedent(MIGRATION_SNIPPET.format(code=code, name=name)))
        self.stdout.write(
            "下一步: 1) 编辑 runner.py 中「用户实现区」注释  "
            "2) 在「算法管理」新增记录(或已存在)  3) python manage.py test nas  "
            "4) 见 docs/add-algorithm.md"
        )
