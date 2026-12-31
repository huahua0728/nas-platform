# 🧬 NAS 神经架构搜索平台

[![license](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE) [![python](https://img.shields.io/badge/python-%3E%3D3.11-green.svg)](https://python.org/) [![node](https://img.shields.io/badge/node-%3E%3D20.0-brightgreen)](web/.nvmrc)

**可视化 NAS 实验工作台**：内置 **22 种算法**、**20 个数据集**，Web 界面选择算法与数据集、一键提交搜索、实时查看训练曲线与架构演化、从头重训评估与多任务对比，无需手写训练脚本。

[English](README.md) · [英文快速开始](docs/en/quickstart.md) · [算法清单](docs/algorithms.md) · [接入新算法](docs/add-algorithm.md) · [贡献指南](CONTRIBUTING.md) · [路线图](docs/ROADMAP.md) · [更新日志](CHANGELOG.md)

> 管理底座：[django-vue3-admin](https://gitee.com/huge-dream/django-vue3-admin)（RBAC / 菜单 / 用户）。NAS 核心代码边界：[`backend/plugins/nas/`](backend/plugins/nas/README.md) 与 `web/src/views/nas/`，License 说明见 [LICENSE-NOTES](docs/LICENSE-NOTES.md)。

---

## ✨ 核心能力

| 能力 | 说明 |
| --- | --- |
| 🧠 算法管理 | 内置 7 大类 22 种算法；超参数 Schema（类型/范围/默认值）自动渲染表单。界面创建新算法自动生成 runner 脚手架 |
| 🎚️ 参数预设 | 搜索/重训均支持 `quick` 快速验证(CPU) / `demo` 中间档(CPU) / `paper` 标准配置(建议 GPU) 三档 |
| 📦 数据集管理 | 20 个数据集：CIFAR-10/100、MNIST 系列、SVHN、STL-10、Tiny-ImageNet、ImageNet-16/10/100/1k、迁移数据集（Food-101 / Pets / DTD / Cars / Aircraft / Places365）与自定义 `ImageFolder`。公共集自动下载；ImageNet-1k/100/10 需本地路径，ImageNet-16 需手动下载 NAS-Bench-201 数据包 |
| 🚀 任务提交 | 一键「算法 + 数据集 + 参数」，自动校验参数合法性、任务类型兼容性与重训规模对齐 |
| ⚙️ 异步训练 | Redis 可用时走 Celery（需另开 Worker，solo 池）；无 Redis 降级后台线程。实时进度、日志、心跳、取消 |
| 🔁 重训评估 | 搜索完成后按派生架构从头重训，在官方测试集评估真实精度——重训精度是主结论 |
| 📈 结果可视化 | 训练曲线、DARTS alpha 演化热力图、离散 cell / 架构图、候选采样柱状图、多目标 Pareto 前沿、平行坐标图 |
| 🧪 实验组 | 多 seed 批量提交，自动汇总 mean±std，实验组状态跟踪 |
| ⚖️ 任务对比 | 多任务对比、baseline 对照、对比报告导出 |
| 📤 导出与复现 | 结果 ZIP（config / summary / 指标 CSV / `reproduce.sh`）、环境快照、CLI `nas_submit` / `nas_reproduce`、可选 TensorBoard |
| 🗄️ 历史与审计 | 任务、指标、架构全部持久化；操作审计与结构化日志 |
| 🔌 插件生态 | 第三方算法通过 setuptools `entry_points`（`nas.algorithms`）注册，无需 fork 仓库 |

## 🧪 内置算法（22 种）

完整清单（论文、参数、能力）见 [docs/algorithms.md](docs/algorithms.md)。

| 类别 | 算法 |
| --- | --- |
| 可微分（梯度） | [DARTS](https://arxiv.org/abs/1806.09055) · [PC-DARTS](https://arxiv.org/abs/1907.05737) · [DrNAS](https://arxiv.org/abs/2006.10355) · [SNAS](https://arxiv.org/abs/1812.09926) |
| 强化学习 | [ENAS](https://arxiv.org/abs/1802.03268) · [NASNet](https://arxiv.org/abs/1707.07012) · [MnasNet](https://arxiv.org/abs/1807.11626) |
| 进化 | [RE](https://arxiv.org/abs/1802.01548) · [AmoebaNet](https://arxiv.org/abs/1802.01548) · 遗传算法 · 局部搜索 |
| 多目标进化 | NSGA-II · MOEA/D（精度↑ vs 参数量↓，输出 Pareto 前沿） |
| 贝叶斯 / 神经预测器 | GP-BO · [BANANAS](https://arxiv.org/abs/1910.11858) · [NPENAS](https://arxiv.org/abs/2003.12857) |
| 随机基线 | RSPS（参数共享） · Random Search |
| 零成本代理（免训练） | [SynFlow](https://arxiv.org/abs/2006.05467) · [NASWOT](https://arxiv.org/abs/2006.04647) · [SNIP](https://arxiv.org/abs/1810.02340) · [GraSP](https://arxiv.org/abs/2002.07376) |

> 零成本代理分数用于免训练排序候选架构，**不是精度**，请用重训验证。

## 🏃 快速开始

本地开发需要 Python >= 3.11、Node.js >= 20 和 Yarn Classic 1.22.22。若尚未安装 Yarn，可运行 `npm install --global yarn@1.22.22`。

在仓库根目录运行 `make install`，即可安装 Python 依赖和 `web/yarn.lock` 锁定的前端依赖。单独安装后端或前端依赖可分别运行 `make install-backend` 或 `make install-web`。

默认数据库为 SQLite3，可选 MySQL 8.0。Redis（用于 Celery 异步任务）和 CUDA 均为可选项，CPU 可运行 `quick` 和 `demo` 档。

```bash
cp .env.example .env                          # Docker 用户
cp backend/conf/env.example.py backend/conf/env.py
make install && make migrate && make init && make demo

make dev-backend    # 终端 1  (:8000)
make dev-worker     # 终端 2  (Redis 已开时必须；solo 池)
make dev-web        # 终端 3  (:8080)
```

登录 **superadmin / admin123456** → 左侧 **「NAS 平台」**。MNIST / CIFAR-10 与全部内置算法已预置；`make demo` 导入带合成曲线的演示任务。

| 预设 | 用途 |
| --- | --- |
| 快速验证(CPU) | 数分钟跑通流程 |
| 中间档(CPU) | 观察架构权重分化 |
| 标准配置 | 接近论文规模（建议 GPU） |

> Redis 已开时必须启动 Worker，否则任务一直排队：`celery -A application worker -l info --pool=solo --concurrency=1`

**Docker**：`make docker-up` → `make docker-init`（Celery 容器已配置 solo 池）。

```bash
docker compose up -d --build
docker exec -it dvadmin3-django python manage.py migrate
docker exec -it dvadmin3-django python manage.py init
docker exec -it dvadmin3-django python manage.py nas_seed_demo
# 前端 http://127.0.0.1:8080 · 后端 http://127.0.0.1:8080/api
```

### 脚本化实验（CLI）

```bash
cd backend
python manage.py nas_submit --create --config export/config.json --phase search
python manage.py nas_submit --task-id 1 --phase retrain
python manage.py nas_reproduce --from-export nas-task-1.zip
# GPU 队列 Worker: celery -A application worker -l info --pool=solo --concurrency=1 -Q nas_gpu
tensorboard --logdir logs/nas/tensorboard   # params.tensorboard=true 时
```

## 📸 演示截图

欢迎 PR 补充演示 GIF——录制规范与命名见 [docs/screenshots/README.md](docs/screenshots/README.md)。可先 `make demo` 本地体验界面。

## 📁 仓库结构

```
backend/plugins/nas/    # NAS 核心: models / views / services / algorithms / datasets / experiment / analysis
web/src/views/nas/      # NAS 前端: algorithm / dataset / task / dashboard
docs/                   # 快速开始、算法清单、接入新算法、路线图、License 说明
docker_env/             # Docker 构建上下文
```

## 📚 文档索引

- [算法清单](docs/algorithms.md) — 22 种算法的分类、论文、预设与能力
- [英文快速开始](docs/en/quickstart.md) · [接入新算法](docs/add-algorithm.md)
- [插件边界](backend/plugins/nas/README.md) · [路线图](docs/ROADMAP.md) · [更新日志](CHANGELOG.md)
- [贡献指南](CONTRIBUTING.md) · [Good First Issues](docs/GOOD_FIRST_ISSUES.md) · [License 说明](docs/LICENSE-NOTES.md)

## 🤝 贡献与许可

欢迎 Issue / PR，见 [CONTRIBUTING.md](CONTRIBUTING.md) 与 [行为准则](CODE_OF_CONDUCT.md)。安全漏洞请按 [SECURITY.md](SECURITY.md) 私下报告。Apache-2.0，见 [LICENSE](LICENSE) 与 [NOTICE](NOTICE)；第三方署名见 [docs/LICENSE-NOTES.md](docs/LICENSE-NOTES.md)。