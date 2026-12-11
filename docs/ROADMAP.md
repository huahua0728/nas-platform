# NAS 平台路线图

## ✅ v0.1 开源就绪

- [x] DARTS 端到端（搜索 / 重训 / 可视化 / 导出）
- [x] 操作审计日志
- [x] Docker Celery solo 池
- [x] 健康检查 / 日志下载 / 演示数据
- [x] 贡献文档与 CI 骨架
- [x] 社区文档（行为准则 / 安全政策 / PR 模板）

## ✅ v0.2 算法与数据

- [x] 随机基线（Random Search / RSPS）
- [x] 20 个数据集（CIFAR-100、MNIST 系列、SVHN、STL-10、Tiny-ImageNet、ImageNet-16/10/100/1k、迁移数据集）
- [x] ImageFolder 自定义数据集
- [x] 实验可复现 CLI (`nas_submit` / `nas_reproduce`) 与环境快照
- [x] 重训权重/ONNX 导出 ZIP
- [x] 插件算法 entry_points (`nas.algorithms`)

## ✅ v0.3 研究体验

- [x] 重训评估阶段（从头重训，测试集精度为主结论）
- [x] 架构演化热力图（算子权重收敛可视化）
- [x] 多目标对比（Acc vs Params Pareto 前沿 / 平行坐标 / 对比报告）
- [x] 实验组多 seed 批量提交与 mean±std 汇总
- [x] 参数预设三档（quick / demo / paper）
- [x] TensorBoard 可选集成（params.tensorboard=true）
- [x] 计算设备选择与一阶近似开关
- [x] 候选采样柱状图 / 日志管理 / 任务分页

## ✅ v0.4 算法生态（22 种内置算法）

- [x] 可微分族：PC-DARTS / DrNAS / SNAS
- [x] 强化学习族：ENAS / NASNet / MnasNet（含 CIFAR-10 参考配置）
- [x] 进化族：RE / AmoebaNet / GA / Local Search
- [x] 多目标族：NSGA-II / MOEA/D
- [x] 贝叶斯/神经预测器族：GP-BO / BANANAS / NPENAS
- [x] 零成本代理族：SynFlow / NASWOT / SNIP / GraSP

## 🚧 计划中

- [ ] Optuna 超参搜索
- [ ] 插件化算法包规范文档与示例包（entry_points 机制已可用）
- [ ] 英文 UI 完整 i18n
- [ ] 示例 Notebook
- [ ] 演示 GIF（见 [screenshots/README.md](screenshots/README.md)）

欢迎通过 Issue / PR 调整优先级。