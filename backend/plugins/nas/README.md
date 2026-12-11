# NAS 插件 (`backend/plugins/nas`)

本目录是 **Nas 算法平台** 的核心边界，与 dvadmin 管理底座解耦。

## 目录结构

```
nas/
├── models.py          # NasAlgorithm / NasDataset / NasTask / NasMetric / NasResult / NasExperimentGroup
├── views.py           # REST API
├── serializers.py     # 序列化
├── services.py        # Celery/线程调度、心跳、日志、健康检查
├── tasks.py           # Celery 任务入口
├── experiment.py      # 实验组: 多 seed 批量创建与 mean±std 统计
├── analysis/          # Pareto 前沿计算(多目标对比)
├── algorithms/        # 22 种内置算法 + protocol/registry/capabilities/presets/runner_base 契约
│   ├── darts/ pcdarts/ drnas/ snas/                 # 可微分
│   ├── enas/ nasnet/ mnasnet/ rl_nas/               # 强化学习(rl_nas 为共享控制器)
│   ├── re/ amoebanet/ genetic_algorithm/ local_search/  # 进化
│   ├── nsga2/ moead/                                # 多目标
│   ├── gp_bo/ bananas/ npenas/ surrogate.py         # 贝叶斯/神经预测器
│   ├── rsps/ random_search/ supernet.py             # 随机基线与共享超网
│   └── synflow/ naswot/ snip/ grasp/ zero_cost*.py  # 零成本代理
├── datasets/          # 20 个数据集 builder(cifar/mnist 系列/svhn/stl10/tiny_imagenet/imagenet/迁移集/imagefolder)
├── configs/           # ENAS/MnasNet CIFAR-10 搜索与重训参考配置
├── validation.py      # 参数/兼容性/重训规模校验
├── export.py          # 结果 ZIP 导出(config/summary/指标 CSV/reproduce.sh)
├── reproducibility.py # 环境快照
├── cli_actions.py     # nas_submit / nas_reproduce 共享动作层
├── audit.py           # 操作审计
├── structured_log.py  # 结构化日志
├── stream.py          # 实时日志/进度流
├── tensorboard_sink.py# 可选 TensorBoard 集成(params.tensorboard=true)
├── ui_config.py       # 菜单与 UI 定制
├── scaffold.py        # 新算法脚手架
├── errors.py          # 用户可读错误
├── fixtures/          # 初始化数据
├── tests*.py          # 单元测试(含各算法专项)
└── management/commands/
    ├── nas_init_ui.py
    ├── nas_seed_demo.py
    ├── nas_scaffold.py   # 新算法脚手架
    ├── nas_submit.py     # CLI 提交搜索/重训
    └── nas_reproduce.py  # 从导出 ZIP 复现
```

## 注册与加载

- 运行时按 `NasAlgorithm.entry` 加载 runner（`algorithms/registry.py`），fallback: 内置 `ALGORITHM_MODULES` > pip 插件 `entry_points`（组名 `nas.algorithms`）
- 重训/架构图等 UI 由 runner 是否实现 `run_retrain` / `render_artifacts` 自动推断，无需在算法管理手工配置
- 内置算法 **22 种**（清单与论文见 [docs/algorithms.md](../../../docs/algorithms.md)）:
  - 可微分: DARTS · PC-DARTS · DrNAS · SNAS
  - 强化学习: ENAS · NASNet · MnasNet
  - 进化: RE · AmoebaNet · GA · Local Search
  - 多目标: NSGA-II · MOEA/D
  - 贝叶斯/预测器: GP-BO · BANANAS · NPENAS
  - 随机基线: RSPS · Random Search
  - 零成本代理: SynFlow · NASWOT · SNIP · GraSP
- 数据集 **20 个**（`datasets/registry.py`）: `init` 默认种子 MNIST/CIFAR-10，其余在「数据集管理」登记；ImageNet-1k/100/10 需本地路径，ImageNet-16 需 NAS-Bench-201 数据包

## 常用命令

```bash
python manage.py test nas
python manage.py nas_seed_demo          # 演示任务(合成曲线)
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

- [算法清单](../../../docs/algorithms.md)
- [接入新算法](../../../docs/add-algorithm.md)
- [贡献指南](../../../CONTRIBUTING.md)