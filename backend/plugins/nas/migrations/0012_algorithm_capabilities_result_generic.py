# -*- coding: utf-8 -*-
"""算法 capabilities 字段 + NasResult 通用结果字段 + DARTS 能力回填"""
from django.db import migrations, models

DARTS_CAPABILITIES = {
    "phases": ["search", "retrain"],
    "features": ["training_curves", "arch_viz", "metric_extra", "presets"],
    "presets": ["quick", "demo", "paper"],
    "result_type": "genotype",
}


def _backfill_darts_capabilities(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    NasAlgorithm.objects.filter(code="darts").update(capabilities=DARTS_CAPABILITIES)


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0011_nastask_env_snapshot"),
    ]

    operations = [
        migrations.AddField(
            model_name="nasalgorithm",
            name="capabilities",
            field=models.JSONField(
                blank=True, default=dict, help_text="phases/features/presets/result_type, 供前端与调度层判断重训/架构图等",
                verbose_name="算法能力",
            ),
        ),
        migrations.AddField(
            model_name="nasresult",
            name="result_payload",
            field=models.JSONField(
                blank=True, help_text="算法自定义 JSON 结果(非 DARTS 算法使用)", null=True, verbose_name="结构化结果",
            ),
        ),
        migrations.AddField(
            model_name="nasresult",
            name="result_summary",
            field=models.TextField(blank=True, help_text="人类可读的结果摘要", null=True, verbose_name="结果摘要"),
        ),
        migrations.AddField(
            model_name="nasresult",
            name="artifacts",
            field=models.JSONField(
                blank=True, default=dict, help_text="如 arch_image / onnx 等路径", verbose_name="可视化产物",
            ),
        ),
        migrations.RunPython(_backfill_darts_capabilities, migrations.RunPython.noop),
    ]
