# -*- coding: utf-8 -*-
"""补全内置算法描述(RSPS/RE); 若 DARTS/SNAS 描述为空则一并回填"""
from django.db import migrations

DESCRIPTIONS = {
    "darts": (
        "可微分架构搜索: 在 DARTS 超网上用梯度下降联合优化结构与权重, 输出 Genotype。"
        "支持搜索/重训/架构演化图/ONNX 导出。"
    ),
    "snas": (
        "随机可微搜索(SNAS): Gumbel-Softmax 采样离散架构, 单层联合优化权重与架构参数。"
        "与 DARTS 共用 Genotype 搜索空间、重训与架构可视化。"
    ),
    "rsps": (
        "随机搜索+参数共享(RSPS): DARTS 搜索空间上的 baseline。"
        "预热超网共享权重后, 随机采样多个 Genotype 并用共享权重在验证集评估, 取最优。"
        "支持重训、采样柱状图, 可与 DARTS 做 Baseline 对比。"
    ),
    "re": (
        "正则化进化(RE): 在 DARTS Genotype 搜索空间上做 FIFO 种群进化。"
        "初始化种群后, 每轮取最老个体变异得到子代并评估入队, 迭代改进架构。"
        "支持重训、进化候选柱状图, 可与 RSPS 对比。"
    ),
}


def _patch_algorithm_descriptions(apps, schema_editor):
    NasAlgorithm = apps.get_model("nas", "NasAlgorithm")
    for code, text in DESCRIPTIONS.items():
        algo = NasAlgorithm.objects.filter(code=code).first()
        if not algo:
            continue
        # RSPS/RE 强制更新; 其余仅在描述为空时回填, 避免覆盖用户手工修改
        if code in ("rsps", "re") or not (algo.description or "").strip():
            algo.description = text
            algo.save(update_fields=["description"])


class Migration(migrations.Migration):

    dependencies = [
        ("nas", "0028_init_re_algorithm"),
    ]

    operations = [
        migrations.RunPython(_patch_algorithm_descriptions, migrations.RunPython.noop),
    ]
