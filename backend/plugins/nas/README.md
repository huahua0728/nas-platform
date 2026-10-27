# NAS 插件 (`backend/plugins/nas`)

本目录是 **Nas 算法平台** 的核心边界，与 dvadmin 管理底座解耦。

## 目录结构

```
nas/
├── models.py          # NasAlgorithm / NasDataset / NasTask / NasMetric / NasResult
├── views.py           # REST API
├── services.py        # Celery/线程调度、心跳、日志、健康检查
├── algorithms/        # 算法实现 + protocol/registry/capabilities/runner_base 契约
├── datasets/          # 公共数据集加载(cifar10/.../imagenet1k/places365/stanford_cars/emnist 等)
├── export.py          # 结果 ZIP 导出
├── audit.py           # 操作审计
├── reproducibility.py # 环境快照
├── errors.py          # 用户可读错误
├── tests.py           # 单元测试
└── management/commands/
    ├── nas_init_ui.py
    ├── nas_seed_demo.py
    └── nas_scaffold.py  # 新算法脚手架
```

## 注册与加载

- 运行时按 `NasAlgorithm.entry` 加载 runner（`algorithms/registry.py`）
- 重训/架构图等 UI 由 runner 是否实现 `run_retrain` / `render_artifacts` 自动推断，无需在算法管理手工配置
- 内置算法: **DARTS** · **RSPS** · **SNAS** · **RE** · **ENAS** · **NASNet** · **AmoebaNet** · **MnasNet** (`algorithms/darts|rsps|snas|re|enas|nasnet|amoebanet|mnasnet/`)

## 常用命令

```bash
python manage.py test nas
python manage.py nas_seed_demo          # DARTS / RSPS / SNAS / RE 演示任务
python manage.py nas_seed_demo --only re --force
python manage.py nas_init_ui
python manage.py nas_scaffold my_algo --name "My NAS"   # 或在「算法管理」界面创建(自动 scaffold)

# CLI 提交与复现(脚本化实验)
python manage.py nas_submit --create --config export/config.json --phase search
python manage.py nas_submit --task-id 1 --phase retrain
python manage.py nas_reproduce --from-export nas-task-1.zip

# GPU 队列 Worker (params.celery_queue=nas_gpu)
celery -A application worker -l info --pool=solo --concurrency=1 -Q nas_gpu
tensorboard --logdir logs/nas/tensorboard
```

## 文档

- [接入新算法](../../../docs/add-algorithm.md)
- [贡献指南](../../../CONTRIBUTING.md)
