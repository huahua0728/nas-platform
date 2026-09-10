# 初始化: manage.py init 时自动执行(在system初始化之后), 新环境一键带出NAS菜单与UI定制
import os

import django

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "application.settings")
django.setup()

from dvadmin.system.models import Menu, SystemConfig

from nas.builtin import ensure_builtin_datasets
from nas.models import NasDataset
from nas.ui_config import init_nas_ui


class Initialize:

    def __init__(self, reset=False, app="nas"):
        self.reset = reset
        self.app = app

    def run(self):
        init_nas_ui(Menu, SystemConfig)
        ensure_builtin_datasets(NasDataset)


if __name__ == "__main__":
    Initialize(app="nas").run()
