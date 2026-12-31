# 贡献指南

感谢考虑为本 NAS 平台贡献代码！本仓库在 [django-vue3-admin](https://gitee.com/huge-dream/django-vue3-admin) 之上扩展 **NAS 插件**（`backend/plugins/nas/`）。

## 开发环境

本地开发需要 Python >= 3.11、Node.js >= 20 和 Yarn Classic 1.22.22。若尚未安装 Yarn，可运行 `npm install --global yarn@1.22.22`。

请在仓库根目录运行以下命令。`make install` 会安装前后端依赖，也可用 `make install-backend` 或 `make install-web` 分别安装。

```bash
cp .env.example .env          # Docker 用户
cp backend/conf/env.example.py backend/conf/env.py
make install && make migrate && make init && make demo
make dev-backend                # 终端 1
make dev-worker                 # 终端 2 (Redis 可用时)
make dev-web                    # 终端 3
```

## 测试

```bash
make test
# 或
cd backend && python manage.py test nas
```

PR 前请确保 NAS 相关测试通过。新增算法请补充 `backend/plugins/nas/tests.py` 中的校验/逻辑测试。

## 代码范围

| 目录 | 说明 |
|------|------|
| `backend/plugins/nas/` | **NAS 核心**：模型、API、算法、导出、审计 |
| `web/src/views/nas/` | NAS 前端页面 |
| `docs/` | 文档与截图 |
| 其余 dvadmin 目录 | 管理底座，非 NAS 功能改动请尽量小 |

## 提交规范

- 一个 PR 只做一件事（修 bug / 加算法 / 文档 分开提）
- 提交信息用中文或英文均可，说明 **为什么** 改
- 请在 `web/` 目录用 Yarn 修改前端依赖，并一起提交 `web/package.json` 和 `web/yarn.lock`。
- 不要提交 `.env`、`conf/env.py`、数据库文件、训练产物

## 新算法接入

见 [docs/add-algorithm.md](docs/add-algorithm.md)。

## Good First Issues

见 [docs/GOOD_FIRST_ISSUES.md](docs/GOOD_FIRST_ISSUES.md)。

## 行为准则与安全

- 参与社区请遵守 [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
- 发现安全漏洞请**勿开公开 Issue**，按 [SECURITY.md](SECURITY.md) 私下报告
- PR 请使用仓库自带的 PR 模板并完成自检清单

## License

见 [docs/LICENSE-NOTES.md](docs/LICENSE-NOTES.md)。贡献即表示同意按仓库 License 授权。
