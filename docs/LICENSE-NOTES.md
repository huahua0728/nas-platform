# License 说明

## 仓库整体

根目录 [LICENSE](../LICENSE) 为 **Apache License 2.0**（继承自 django-vue3-admin / dvadmin 生态）。

## NAS 插件

- **路径**: `backend/plugins/nas/`、`web/src/views/nas/`、`docs/` 中与 NAS 相关的文档与截图
- **性质**: 在本仓库内作为插件扩展开发，与上游 admin 框架解耦
- **授权**: 随仓库整体以 Apache-2.0 发布；开源时请保留 LICENSE 与本说明

## 上游依赖

| 组件 | 说明 |
|------|------|
| django-vue3-admin | Web 管理底座（RBAC、菜单、用户等） |
| PyTorch / torchvision | DARTS 训练运行时依赖 |
| DARTS 实现参考 | `backend/plugins/nas/algorithms/darts/` 注释中已标明参考来源 |

二次分发或商用前请自行核对上游各组件 License 是否满足你的场景。
