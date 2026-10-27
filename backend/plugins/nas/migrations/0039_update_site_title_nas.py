# -*- coding: utf-8 -*-
"""站点标题 Nas -> NAS"""
from django.db import migrations


def _update_site_title(apps, schema_editor):
    from nas.ui_config import apply_ui_customization

    apply_ui_customization(
        apps.get_model('system', 'Menu'),
        apps.get_model('system', 'SystemConfig'),
    )


class Migration(migrations.Migration):

    dependencies = [
        ('nas', '0038_add_dashboard_menu'),
    ]

    operations = [
        migrations.RunPython(_update_site_title, migrations.RunPython.noop),
    ]
