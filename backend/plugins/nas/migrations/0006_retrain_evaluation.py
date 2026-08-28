# -*- coding: utf-8 -*-
"""
重训评估阶段: 模型字段扩展
- NasMetric.phase: 区分架构搜索/重训评估两个阶段的每轮指标
- NasResult.eval_best_acc/eval_best_epoch: 重训后的最终精度
- NasTask.retrain_params/current_phase: 重训参数与当前阶段
- NasAlgorithm.retrain_params_schema: 重训参数定义(并为DARTS填充默认值)
"""
from django.db import migrations, models

# DARTS重训评估默认参数定义(论文配置: 600轮/36通道/20层, 此处默认值兼顾CPU可用性)
DARTS_RETRAIN_SCHEMA = {
    "epochs": {"label": "重训轮次", "type": "number", "default": 100, "min": 1},
    "init_channels": {"label": "初始通道数", "type": "number", "default": 36, "min": 1},
    "layers": {"label": "网络层数", "type": "number", "default": 20, "min": 2},
    "learning_rate": {"label": "学习率", "type": "number", "default": 0.025, "step": 0.001},
    "batch_size": {"label": "批大小", "type": "number", "default": 96, "min": 1},
    "weight_decay": {"label": "权重衰减", "type": "number", "default": 0.0003, "step": 0.0001},
    "drop_path_prob": {"label": "DropPath概率", "type": "number", "default": 0.2, "step": 0.05, "min": 0, "max": 1},
    "auxiliary": {"label": "辅助损失", "type": "boolean", "default": True},
    "cutout": {"label": "Cutout增强", "type": "boolean", "default": True},
    "device": {
        "label": "计算设备",
        "type": "select",
        "options": ["auto", "cuda", "mps", "cpu"],
        "default": "auto",
    },
    "max_batches": {
        "label": "每轮最大batch数",
        "type": "number",
        "min": 1,
        "placeholder": "留空=不限制(CPU快速验证用)",
    },
}


def _fill_retrain_schema(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    algo = NasAlgorithm.objects.filter(code="darts").first()
    if algo is not None and not algo.retrain_params_schema:
        algo.retrain_params_schema = DARTS_RETRAIN_SCHEMA
        algo.save(update_fields=["retrain_params_schema"])


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0005_init_darts_algorithm"),
    ]

    operations = [
        migrations.AddField(
            model_name="nasalgorithm",
            name="retrain_params_schema",
            field=models.JSONField(
                default=dict,
                help_text="重训评估阶段(按搜索出的架构从头训练)的参数定义, 前端据此动态渲染表单",
                verbose_name="重训参数定义",
            ),
        ),
        migrations.AddField(
            model_name="nastask",
            name="retrain_params",
            field=models.JSONField(default=dict, help_text="重训评估阶段提交时最终使用的参数", verbose_name="重训参数"),
        ),
        migrations.AddField(
            model_name="nastask",
            name="current_phase",
            field=models.CharField(
                choices=[("search", "架构搜索"), ("retrain", "重训评估")],
                default="search",
                help_text="search=架构搜索 retrain=重训评估",
                max_length=20,
                verbose_name="当前阶段",
            ),
        ),
        migrations.AddField(
            model_name="nasmetric",
            name="phase",
            field=models.CharField(
                choices=[("search", "架构搜索"), ("retrain", "重训评估")],
                default="search",
                help_text="search=架构搜索 retrain=重训评估",
                max_length=20,
                verbose_name="阶段",
            ),
        ),
        migrations.AlterUniqueTogether(
            name="nasmetric",
            unique_together={("task", "phase", "epoch")},
        ),
        migrations.AlterModelOptions(
            name="nasmetric",
            options={"ordering": ["task", "phase", "epoch"], "verbose_name": "NAS训练指标", "verbose_name_plural": "NAS训练指标"},
        ),
        migrations.AlterField(
            model_name="nasresult",
            name="best_acc",
            field=models.FloatField(blank=True, null=True, verbose_name="搜索最优准确率(%)"),
        ),
        migrations.AlterField(
            model_name="nasresult",
            name="best_epoch",
            field=models.IntegerField(blank=True, null=True, verbose_name="搜索最优轮次"),
        ),
        migrations.AddField(
            model_name="nasresult",
            name="eval_best_acc",
            field=models.FloatField(
                blank=True, help_text="按搜索出的架构从头重训后的测试集最优准确率", null=True, verbose_name="重训最优准确率(%)",
            ),
        ),
        migrations.AddField(
            model_name="nasresult",
            name="eval_best_epoch",
            field=models.IntegerField(blank=True, null=True, verbose_name="重训最优轮次"),
        ),
        migrations.RunPython(_fill_retrain_schema, migrations.RunPython.noop),
    ]
