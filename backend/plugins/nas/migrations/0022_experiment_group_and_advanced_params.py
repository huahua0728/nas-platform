# -*- coding: utf-8 -*-
"""实验组 + 任务 seed/实验组关联 + tensorboard/celery_queue 参数"""
import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

ADVANCED_PARAM_FIELDS = {
    "tensorboard": {
        "type": "boolean",
        "label": "TensorBoard",
        "default": False,
        "help": "写入 logs/nas/tensorboard/task_<id>/, 可用 tensorboard --logdir 查看",
    },
    "celery_queue": {
        "type": "string",
        "label": "Celery 队列",
        "default": "",
        "help": "留空走默认队列; GPU Worker 示例: nas_gpu",
    },
    "num_workers": {
        "type": "number",
        "label": "DataLoader workers",
        "default": 0,
        "min": 0,
        "max": 8,
        "help": "Celery solo 下建议 0; 本地调试可设 2-4",
    },
}


def _patch_params_schema(schema):
    schema = dict(schema or {})
    for key, field in ADVANCED_PARAM_FIELDS.items():
        if key not in schema:
            schema[key] = field
    return schema


def _patch_algorithms(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    for algo in NasAlgorithm.objects.filter(code__in=["darts", "rsps"]):
        algo.params_schema = _patch_params_schema(algo.params_schema)
        algo.retrain_params_schema = _patch_params_schema(algo.retrain_params_schema)
        algo.save(update_fields=["params_schema", "retrain_params_schema"])


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0021_imagefolder_dataset_and_onnx"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="NasExperimentGroup",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("description", models.CharField(blank=True, help_text="描述", max_length=255, null=True, verbose_name="描述")),
                ("modifier", models.CharField(blank=True, help_text="修改人", max_length=255, null=True, verbose_name="修改人")),
                ("dept_belong_id", models.CharField(blank=True, help_text="数据归属部门", max_length=255, null=True, verbose_name="数据归属部门")),
                ("update_datetime", models.DateTimeField(auto_now=True, help_text="修改时间", null=True, verbose_name="修改时间")),
                ("create_datetime", models.DateTimeField(auto_now_add=True, help_text="创建时间", null=True, verbose_name="创建时间")),
                ("name", models.CharField(max_length=100, verbose_name="实验组名称")),
                ("params", models.JSONField(default=dict, verbose_name="搜索参数")),
                ("retrain_params", models.JSONField(blank=True, default=dict, verbose_name="重训参数")),
                ("seeds", models.JSONField(default=list, help_text="如 [1,2,3]", verbose_name="随机种子列表")),
                ("auto_retrain", models.BooleanField(default=False, verbose_name="搜索完成后自动重训")),
                ("status", models.CharField(
                    choices=[
                        ("pending", "待提交"),
                        ("running", "进行中"),
                        ("success", "全部成功"),
                        ("partial", "部分成功"),
                        ("failed", "失败"),
                    ],
                    default="pending",
                    max_length=20,
                    verbose_name="状态",
                )),
                ("notes", models.TextField(blank=True, null=True, verbose_name="备注")),
                ("creator", models.ForeignKey(
                    db_constraint=False, help_text="创建人", null=True,
                    on_delete=django.db.models.deletion.SET_NULL,
                    related_query_name="creator_query", to=settings.AUTH_USER_MODEL,
                    verbose_name="创建人",
                )),
                ("algorithm", models.ForeignKey(
                    db_constraint=False, on_delete=django.db.models.deletion.PROTECT,
                    related_name="experiment_groups", to="nas.nasalgorithm", verbose_name="算法",
                )),
                ("dataset", models.ForeignKey(
                    db_constraint=False, on_delete=django.db.models.deletion.PROTECT,
                    related_name="experiment_groups", to="nas.nasdataset", verbose_name="数据集",
                )),
            ],
            options={
                "verbose_name": "NAS实验组",
                "verbose_name_plural": "NAS实验组",
                "db_table": "dvadmin_nas_experiment_group",
                "ordering": ["-create_datetime"],
            },
        ),
        migrations.AddField(
            model_name="nastask",
            name="experiment_group",
            field=models.ForeignKey(
                blank=True, db_constraint=False, null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="tasks", to="nas.nasexperimentgroup", verbose_name="所属实验组",
            ),
        ),
        migrations.AddField(
            model_name="nastask",
            name="seed",
            field=models.IntegerField(blank=True, null=True, verbose_name="随机种子"),
        ),
        migrations.RunPython(_patch_algorithms, migrations.RunPython.noop),
    ]
