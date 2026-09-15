# Generated manually for NAS open-source readiness

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0010_operation_log_api_whitelist"),
    ]

    operations = [
        migrations.AddField(
            model_name="nastask",
            name="env_snapshot",
            field=models.JSONField(
                blank=True,
                default=dict,
                help_text="训练开始时的 Python/PyTorch/CUDA/参数快照, 用于复现",
                verbose_name="环境快照",
            ),
        ),
    ]
