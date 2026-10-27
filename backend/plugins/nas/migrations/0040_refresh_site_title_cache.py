# -*- coding: utf-8 -*-
"""刷新站点标题配置缓存 (0039 bulk update 未触发 save 信号)"""
from django.db import migrations


def _refresh_site_title_cache(apps, schema_editor):
    from application import dispatch
    from nas.ui_config import SITE_TITLE, TITLE_CONFIG_KEYS

    SystemConfig = apps.get_model('system', 'SystemConfig')
    SystemConfig.objects.filter(key__in=TITLE_CONFIG_KEYS).update(value=SITE_TITLE)
    dispatch.refresh_system_config()


class Migration(migrations.Migration):

    dependencies = [
        ('nas', '0039_update_site_title_nas'),
    ]

    operations = [
        migrations.RunPython(_refresh_site_title_cache, migrations.RunPython.noop),
    ]
