# -*- coding: utf-8 -*-
from django.db import migrations

from nas.permissions import ensure_operation_log_api_whitelist


def _forward(apps, schema_editor):
    ensure_operation_log_api_whitelist(apps.get_model("system", "ApiWhiteList"))


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0009_grant_operation_log_permissions"),
    ]

    operations = [
        migrations.RunPython(_forward, migrations.RunPython.noop),
    ]
