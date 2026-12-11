# 更新日志

本文件格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)。
管理底座为 [django-vue3-admin](https://gitee.com/huge-dream/django-vue3-admin) v3.0.0（底座历史见文末与上游仓库）；本文件记录 **NAS 平台** 的变更。

## [Unreleased]

### Added

- **22 种内置算法（7 大类）**，清单见 [docs/algorithms.md](docs/algorithms.md)：
  - 可微分：DARTS / PC-DARTS / DrNAS / SNAS
  - 强化学习：ENAS / NASNet / MnasNet（附 CIFAR-10 搜索/重训参考配置）
  - 进化：RE / AmoebaNet / 遗传算法 / 局部搜索
  - 多目标：NSGA-II / MOEA/D（Pareto 前沿）
  - 贝叶斯/神经预测器：GP-BO / BANANAS / NPENAS
  - 随机基线：RSPS / Random Search
  - 零成本代理（免训练）：SynFlow / NASWOT / SNIP / GraSP
- **20 个数据集**：CIFAR-10/100、MNIST/FashionMNIST/KMNIST/EMNIST、SVHN、STL-10、Tiny-ImageNet、ImageNet-16/10/100/1k、Food-101/Oxford-Pets/DTD/Stanford-Cars/FGVC-Aircraft/Places365、自定义 ImageFolder
- **重训评估阶段**：按搜索出的架构从头重训，官方测试集评估真实精度；重训规模对齐校验
- **实验组**：多 seed 批量提交、mean±std 汇总、组状态跟踪
- **架构演化热力图**：可视化搜索过程算子权重收敛
- **参数预设三档**：quick 快速验证(CPU) / demo 中间档(CPU) / paper 标准配置
- **可视化增强**：多目标 Pareto 前沿、平行坐标图、候选采样柱状图、对比报告导出
- **导出与复现**：结果 ZIP（config/summary/指标 CSV/reproduce.sh）、环境快照、CLI `nas_submit` / `nas_reproduce`
- **TensorBoard 可选集成**（`params.tensorboard=true`）
- **计算设备选择与一阶近似开关**
- **算法脚手架**：界面创建算法自动生成 runner 与测试模板；第三方包 `entry_points` 注册
- **日志管理**：操作审计、结构化日志、任务日志面板
- **任务管理增强**：分页栏、卡片网格、仪表盘、任务推荐
- **一键命令与 Docker**：Makefile（install/migrate/init/demo/dev-*/test/docker-*）、docker-compose（Celery solo 池）
- **演示数据**：`nas_seed_demo`（DARTS/RSPS/SNAS/RE 合成曲线任务）

### Changed

- 清理与 NAS 无关的框架页面与后端模块（Area/LoginLog 等），精简公开仓库
- env 模板默认 SQLite3，开箱即用
- 站点标题改为「Nas 算法平台」，隐藏默认首页；NAS 菜单与 UI 定制随 migrate+init 自动应用

### Fixed

- 小层数下二阶近似崩溃
- 任务页分页栏被挤出视口（按钮移入动作栏）
- 补充 NAS 模型初始迁移 0001（新环境建表必需）

---

## 底座历史：Django-Vue3-Admin v3.0.0

1. 新增：列权限管理与授权
2. 新增：代码新版本发布后，进行升级提醒
3. 优化：角色管理中按钮权限的操作
4. 优化：websocket 连接状态显示
5. 优化：初始化获取系统配置与字典配置，进行动态渲染登录页面
6. 修复：登录页面中系统配置不生效问题
7. 其他优化