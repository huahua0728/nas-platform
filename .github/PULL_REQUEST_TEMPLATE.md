## 关联 Issue

<!-- 例如: Closes #123；无关联 Issue 请说明动机 -->

## 变更类型

- [ ] Bug 修复
- [ ] 新功能（新算法 / 新数据集 / 新页面等）
- [ ] 文档
- [ ] 重构 / 性能优化
- [ ] CI / 构建 / 部署

## 变更说明

<!-- 做了什么、为什么这么做；新算法请说明搜索空间与参考论文 -->

## 自检清单

- [ ] `make test`（`python manage.py test nas`）通过
- [ ] 前端改动已本地 `yarn dev` 验证；UI 变更附截图 / GIF
- [ ] 涉及参数 / API / 算法行为变更时，已同步更新相关文档（README / docs/algorithms.md / add-algorithm.md / CHANGELOG）
- [ ] 未提交密钥、真实密码、内网地址、内部资料（`.env`、`conf/env.py`、docx 等）
- [ ] 新算法遵循 runner 契约（`docs/add-algorithm.md`），未强行修改 DARTS 专属组件

## 截图 / 补充材料

<!-- UI 变更必填；其他可选 -->