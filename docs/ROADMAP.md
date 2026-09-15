# NAS 平台路线图

## v0.1 开源就绪（当前）

- [x] DARTS 端到端（搜索 / 重训 / 可视化 / 导出）
- [x] 操作审计日志
- [x] Docker Celery solo 池
- [x] 健康检查 / 日志下载 / 演示数据
- [x] 贡献文档与 CI 骨架

## v0.2 算法与数据

- [x] 第二个 baseline 算法（Random Search / RSPS）
- [x] CIFAR-100
- [x] 实验可复现 CLI (`nas_submit` / `nas_reproduce`)
- [x] ImageFolder 自定义数据集
- [x] 重训权重/ONNX 导出 ZIP
- [x] 插件算法 entry_points (`nas.algorithms`)

## v0.3 研究体验

- [x] 多目标对比（Acc vs Params vs FLOPs Pareto）
- [x] 实验组多 seed 批量提交与 mean±std 汇总
- [x] TensorBoard 可选集成（params.tensorboard=true）
- [ ] Optuna 超参搜索

## v0.4 生态

- [ ] 插件化算法包规范
- [ ] 英文 UI 完整 i18n
- [ ] 示例 Notebook

欢迎通过 Issue / PR 调整优先级。
