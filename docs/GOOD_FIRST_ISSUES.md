# Good First Issues

适合首次贡献者的任务（可在 GitHub Issues 中复制为模板）。

## 🟢 文档 / 配置

- [ ] **Docker Celery 文档对齐** — 确认 `docker-compose` 与 README 中 solo worker 说明一致（已基本修复，可补充排障 FAQ）
- [ ] **操作日志英文 i18n** — 为 `action_type_label` 增加英文映射，或接入前端 i18n
- [ ] **补充 NAS 截图/GIF** — 按 [screenshots/README.md](screenshots/README.md) 录制并放入 `docs/screenshots/`
- [ ] **翻译 add-algorithm.md** — 英文版算法接入文档

## 🟡 功能（小范围）

- [x] **CIFAR-100 数据集** — 已接入 `nas/datasets/classification.py`，迁移 `0015_init_cifar100_dataset`
- [ ] **任务完成浏览器通知** — 详情页轮询结束时 `Notification.requestPermission`
- [x] **导出 ONNX** — 重训参数 `export_onnx=true` 可选导出, 含于结果 ZIP
- [x] **CLI 提交任务** — `nas_submit` / `nas_reproduce` 已实现

## 🟠 算法 / 测试

- [x] **Random Search baseline (RSPS)** — 已实现，见 `algorithms/rsps/`
- [x] **API 集成测试** — `health` / `active` / `metrics` / `pareto_compare` 端点
- [x] **错误信息 i18n 英文** — `nas/errors.py` 支持 `lang=en`

## 如何认领

1. 在 Issue 中评论「我来做这个」
2. Fork → 分支 → PR
3. 关联 Issue 编号

详细流程见 [CONTRIBUTING.md](../CONTRIBUTING.md)。
