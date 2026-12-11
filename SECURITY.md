# 安全政策 / Security Policy

## 支持的版本

| 版本 | 支持状态 |
| --- | --- |
| `master`（最新） | ✅ 接受安全修复 |
| 历史版本 / 分叉 | ❌ 请升级到最新版 |

## 报告漏洞

**请勿通过公开 Issue / PR / 讨论区披露安全漏洞。**

请发送邮件至 **[待填写邮箱 / INSERT CONTACT EMAIL]**，标题注明 `[SECURITY]`，并尽量包含：

- 漏洞类型与影响（如越权、路径穿越、任意文件读取、RCE）
- 复现步骤 / PoC（最小化）
- 受影响版本或 commit
- 可能的修复建议（可选）

我们承诺：

- 目标 **7 天内**确认收到并给出初步评估
- 修复发布前对报告内容保密，并在发布说明中致谢报告者（除非你要求匿名）
- 修复后通过 GitHub Security Advisory / Release Notes 公开披露

## 范围

- ✅ 本仓库 NAS 平台代码：`backend/plugins/nas/`（API、任务调度、导出、数据集路径处理）、`web/src/views/nas/`
- ✅ 本仓库的部署配置：`docker-compose.yml`、`docker_env/`、`.env.example`
- ⚠️ 管理底座 django-vue3-admin 自身的问题：请同时参考[上游仓库](https://gitee.com/huge-dream/django-vue3-admin)的安全渠道

## 部署安全提示（非漏洞）

以下属于使用注意事项，不构成漏洞报告：

- 默认账号 `superadmin / admin123456` 仅供本地体验，**生产部署必须修改**
- MySQL / Redis 端口不要暴露到公网；`.env` 中的密码务必替换 `change-me-*` 占位值
- 数据集 `path` 与导出目录涉及服务器文件系统，请限制可访问目录权限
- 训练任务会执行算法 runner 代码，仅允许可信用户创建自定义算法

---

## English Summary

Please **do not open public issues** for security vulnerabilities. Email **[待填写邮箱 / INSERT CONTACT EMAIL]** with `[SECURITY]` in the subject, including reproduction steps, affected version/commit and impact. We aim to acknowledge within 7 days, keep reports confidential until a fix is released, and credit reporters (unless anonymity is requested). Scope: NAS plugin code and deployment configs in this repo; for the django-vue3-admin base shell, also consult upstream. Change default credentials and `change-me-*` passwords before any production deployment.