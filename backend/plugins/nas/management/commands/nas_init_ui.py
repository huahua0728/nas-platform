from django.core.management.base import BaseCommand

from dvadmin.system.models import Menu, SystemConfig

from nas.ui_config import init_nas_ui


class Command(BaseCommand):
    help = '初始化NAS平台UI(创建NAS菜单/隐藏非NAS菜单/设置站点标题), 幂等可重复执行'

    def handle(self, *args, **options):
        result = init_nas_ui(Menu, SystemConfig)
        self.stdout.write(self.style.SUCCESS(f"NAS UI初始化完成: 隐藏{result['hidden']}个菜单(保留NAS与操作日志), 标题={result['title']}"))
