# -*- coding: utf-8 -*-
"""添加 NAS 工作台菜单"""
from django.db import migrations


def _add_dashboard_menu(apps, schema_editor):
    Menu = apps.get_model("system", "Menu")
    from nas.ui_config import ensure_nas_menus

    ensure_nas_menus(Menu)


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0037_init_phase4_extended_datasets"),
    ]

    operations = [
        migrations.RunPython(_add_dashboard_menu, migrations.RunPython.noop),
    ]
