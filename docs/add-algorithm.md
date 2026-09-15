# 接入新 NAS 算法

NAS 插件通过 **DB 元数据(`NasAlgorithm`) + Runner 模块** 扩展。调度层优先读 `entry` 字段, 不再强制改 Python 注册表。

## 1. 脚手架

**推荐: 在「算法管理」界面直接创建**

填写算法名称与标识后保存, 平台会自动:

- 生成 `backend/plugins/nas/algorithms/<code>/runner.py` 与测试模板
- 填充 `entry`、`params_schema`、`default_params` 等默认值
- 校验 runner 模块可加载

无需手动执行终端命令, 也无需重启前端。

**可选: 命令行脚手架(与界面等效)**

```bash
cd backend
python manage.py nas_scaffold my_algo --name "My NAS"
```

适用于 CI 或偏好终端的工作流。生成文件后仍可在「算法管理」登记 DB 记录。

## 2. Runner 契约

实现 `backend/plugins/nas/algorithms/<code>/runner.py`:

| 函数 | 必需 | 说明 |
|------|------|------|
| `run(task_id)` | 是 | 搜索/主训练阶段 |
| `run_retrain(task_id)` | 声明 `retrain` 时 | 重训评估 |
| `render_artifacts(task_id, result)` | 声明 `arch_viz` 时 | 返回 `{"arch_image": "相对media路径"}` |

训练循环使用平台提供的 `TaskCallbacks`(`nas/algorithms/protocol.py`):

- **必需**: `on_epoch(epoch, metrics)`、`is_cancelled()`
- **可选**: `on_epoch_start`、`heartbeat`、`log`

`metrics` 示例:

```python
{
    "train_loss": 0.5, "train_acc": 80.0,
    "val_loss": 0.6, "val_acc": 78.0,
    "extra": {"lr": 0.01},  # DARTS 可含 alphas
}
```

结束时写入 `NasResult`:

- DARTS 类: `genotype` / `genotype_text`
- 通用: `result_payload`(JSON) / `result_summary`(文本) / `artifacts`

参考实现:

- DARTS: `backend/plugins/nas/algorithms/darts/runner.py`
- RSPS (第二个 baseline, 复用 DARTS 搜索空间): `backend/plugins/nas/algorithms/rsps/runner.py`

## 3. 数据库记录

在「算法管理」创建(自动 scaffold + 默认值), 或通过迁移插入 `NasAlgorithm`:

| 字段 | 说明 |
|------|------|
| `code` | 唯一标识, 与目录名一致 |
| `entry` | 如 `nas.algorithms.my_algo.runner` |
| `params_schema` / `default_params` | 搜索参数(前端自动渲染) |
| `retrain_params_schema` | 重训参数(可选) |

平台会根据 Runner 是否实现 `run_retrain` / `render_artifacts` 自动决定重训按钮、架构图等是否展示, **无需在界面手工配置**。

## 4. 数据集

使用公共层 `nas.datasets`, 勿在算法内重复注册:

```python
from nas.datasets import get_search_loaders, get_eval_loaders

train_q, valid_q, in_channels = get_search_loaders(task.dataset, params)
```

新增数据集: 在 `nas/datasets/classification.py` 或新模块中 `register_dataset(code, search_builder, eval_builder)`。

**ImageFolder 自定义集**: 在「数据集管理」使用 code=`imagefolder`(或 `imagefolder_xxx`), 配置 `path` 指向:

```
{path}/train/<类名>/*.jpg
{path}/test/<类名>/*.jpg   # 或 val/
```

### 插件包发布(可选)

第三方算法可通过 setuptools entry_points 注册, 无需 fork 本仓库:

```toml
# pyproject.toml
[project.entry-points."nas.algorithms"]
my_algo = "my_nas_pkg.runner"
```

平台解析顺序: DB `entry` > 内置 `ALGORITHM_MODULES` > entry_points。

## 5. 测试

```bash
python manage.py test nas
```

建议覆盖: 参数校验、capabilities、registry 解析、纯逻辑函数。

## 6. 前端边界: 何时需要改?

接入新算法时, **多数情况只写后端 `runner.py` + 算法管理登记即可**, 前端会自动展示任务列表、参数表单、训练曲线、结果摘要等。

### 零改前端(平台自动适配)

| 能力 | 后端条件 | 前端表现 |
|------|----------|----------|
| 创建任务 / 参数表单 | 配置 `params_schema` | 自动渲染 |
| 训练曲线 | `callbacks.on_epoch` 写入指标 | 任务详情「训练曲线」 |
| 文本/JSON 结果 | 写入 `result_summary` / `result_payload` | 任务详情「搜索结果」 |
| 重训 | 实现 `run_retrain` + 已有搜索结果 | 列表/详情出现「重训」 |
| 架构图 | 实现 `render_artifacts` | 「生成架构图」按钮 |
| 导出 / 日志 / 取消 | 使用平台 `TaskCallbacks` 与标准状态流 | 默认可用 |

### 可能需要改前端(DARTS 专属或扩展体验)

| 场景 | 说明 | 涉及文件(参考) |
|------|------|----------------|
| **参数预设档位** | 创建/重训时的 quick/demo/paper 三档 | `web/src/views/nas/task/presets.ts`, `CreateTask.vue`, `RetrainDialog.vue` |
| **架构演化图** | 仅当 metrics 含 DARTS 结构 `extra.alphas.normal` 时自动显示 | `DartsArchEvolution.vue`, `arch.ts` |
| **与 DARTS 不同的扩展可视化** | 如进化算法种群、RL 策略分布 | 新建独立 Vue 组件, 在 `Detail.vue` 按数据结构条件挂载 |
| **特殊结果展示** | 非 genotype / 非纯文本的复杂结构 | 扩展 `Detail.vue` 或增加结果组件 |

### 判断口诀

1. **只实现 `run()` + 曲线 + 文本结果** → 不改前端  
2. **实现 `run_retrain` / `render_artifacts`** → 仍不改前端  
3. **需要 DARTS 式预设或 alpha 演化图** → 复用或扩展 DARTS 相关组件  
4. **需要全新可视化** → 新写组件, 不要改 DARTS 组件强行通用化  

架构演化面板 **仅在指标里真实出现 `extra.alphas` 数据时显示**, 其他算法不会误展示空图表。

## 7. 开发期 fallback

`nas/algorithms/registry.py` 中 `ALGORITHM_MODULES` 可在本地快捷注册; **生产环境以 DB `entry` 为准**。
