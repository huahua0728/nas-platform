# -*- coding: utf-8 -*-
"""内置数据集: 迁移与 manage.py init 共用, 按 code 幂等写入, 不覆盖用户已改记录"""

BUILTIN_DATASETS = (
    {
        "name": "CIFAR-10",
        "code": "cifar10",
        "task_type": "classification",
        "path": "",
        "num_classes": 10,
        "image_size": 32,
        "status": True,
        "description": "10类自然图像, 32×32。路径留空时首次训练自动下载。",
    },
    {
        "name": "MNIST",
        "code": "mnist",
        "task_type": "classification",
        "path": "",
        "num_classes": 10,
        "image_size": 28,
        "status": True,
        "description": (
            "经典手写数字分类基准, 28×28 单通道灰度, 10 类 (0-9), "
            "训练 6 万 / 测试 1 万张。路径留空自动下载。"
            "常用于 DARTS/RSPS/SNAS/RE 等 NAS 算法的快速验证与 CPU 调试。"
        ),
    },
)


def ensure_builtin_datasets(NasDataset):
    """按 code get_or_create, 已存在则跳过。返回新建条数。"""
    created = 0
    for rec in BUILTIN_DATASETS:
        _, was_created = NasDataset.objects.get_or_create(code=rec["code"], defaults=rec)
        created += int(was_created)
    return created
