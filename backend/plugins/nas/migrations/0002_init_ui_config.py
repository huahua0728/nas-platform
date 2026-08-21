from django.db import migrations


def forward(apps, schema_editor):
    # 新环境migrate时自动应用UI定制(隐藏非NAS菜单/改站点标题)
    from nas.ui_config import apply_ui_customization

    apply_ui_customization(
        apps.get_model('system', 'Menu'),
        apps.get_model('system', 'SystemConfig'),
    )


class Migration(migrations.Migration):

    dependencies = [
        ('nas', '0001_initial'),
        ('system', '0001_initial'),
    ]

    operations = [
        migrations.RunPython(forward, migrations.RunPython.noop),
    ]
