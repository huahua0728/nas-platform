# -*- coding: utf-8 -*-
from django.db import migrations

from nas.permissions import ensure_operation_log_permissions


def _forward(apps, schema_editor):
    ensure_operation_log_permissions(
        apps.get_model("system", "Role"),
        apps.get_model("system", "MenuButton"),
        apps.get_model("system", "RoleMenuButtonPermission"),
        data_range=3,
    )


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0008_ui_log_and_quick_defaults"),
        ("system", "0004_backfill_operation_log_biz"),
    ]

    operations = [
        migrations.RunPython(_forward, migrations.RunPython.noop),
    ]
