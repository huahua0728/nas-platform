# 内置算法清单

平台内置 **7 大类 22 种算法**（注册表：`backend/plugins/nas/algorithms/registry.py`，描述：`algorithms/descriptions.py`）。
多数算法共用 DARTS Genotype 搜索空间，便于横向对比；重训、架构图等能力由 runner 实现自动推断，前端无需手工配置。

- 参数预设：多数算法提供 `quick` 快速验证(CPU) / `demo` 中间档(CPU) / `paper` 标准配置(建议 GPU) 三档，以创建任务页实际展示为准。
- 数据集兼容：按数据集 `task_type` 与算法 `supported_task_types` 自动校验；内置算法均面向图像分类。
- 零成本代理的分数**不是精度**，仅用于免训练排序，请用重训验证真实精度。

## 1. 可微分架构搜索（梯度类，4 种）

| code | 算法 | 论文 | 说明 |
| --- | --- | --- | --- |
| `darts` | DARTS | [arXiv:1806.09055](https://arxiv.org/abs/1806.09055) | 可微分架构搜索：超网上梯度下降联合优化结构与权重，输出 Genotype。支持搜索/重训/架构演化热力图/ONNX 导出，二阶与一阶近似可选 |
| `pcdarts` | PC-DARTS | [arXiv:1907.05737](https://arxiv.org/abs/1907.05737) | 部分连接可微分搜索：每节点只采样 k 个前驱 + 边归一化（beta 参数），显著降低显存。与 DARTS 共用搜索空间、重训与可视化 |
| `drnas` | DrNAS | [arXiv:2006.10355](https://arxiv.org/abs/2006.10355) | Dirichlet 分布替代 softmax 采样架构权重，缓解搜索-评估性能差距，支持渐进式锐化收敛到离散架构 |
| `snas` | SNAS | [arXiv:1812.09926](https://arxiv.org/abs/1812.09926) | Gumbel-Softmax 采样离散架构，单层联合优化权重与架构参数 |

## 2. 强化学习类（3 种）

| code | 算法 | 论文 | 说明 |
| --- | --- | --- | --- |
| `enas` | ENAS | [arXiv:1802.03268](https://arxiv.org/abs/1802.03268) | RL 控制器 + 超网权重共享：预热后采样子架构、训练共享权重并以验证精度更新控制器。可与 NASNet 对比 |
| `nasnet` | NASNet | [arXiv:1707.07012](https://arxiv.org/abs/1707.07012) | RL 控制器采样 cell 结构，每 episode 训练子网络并以验证精度作 reward。经典 RL NAS 代表 |
| `mnasnet` | MnasNet | [arXiv:1807.11626](https://arxiv.org/abs/1807.11626) | 多目标 RL 搜索：精度与参数量/FLOPs 复合 reward 权衡，RL 控制器 + 权重共享 |

> `configs/` 目录提供 ENAS / MnasNet 的 CIFAR-10 搜索与重训参考配置（2h–8h 档）。

## 3. 进化类（4 种）

| code | 算法 | 论文 | 说明 |
| --- | --- | --- | --- |
| `re` | Regularized Evolution | [arXiv:1802.01548](https://arxiv.org/abs/1802.01548) | FIFO 种群进化：每轮取最老个体变异得子代并评估入队。支持重训、进化候选柱状图 |
| `amoebanet` | AmoebaNet | [arXiv:1802.01548](https://arxiv.org/abs/1802.01548) | Regularized Evolution + 锦标赛父代选择，与 RE 的 FIFO 策略形成对比 |
| `genetic_algorithm` | 遗传算法 (GA) | — | 锦标赛选择 + 交叉变异 + 精英保留；每代产生子代替换最差个体 |
| `local_search` | 局部搜索 | — | 从随机架构出发做邻域变异，子代更优则替换。贪心策略，轻量但易陷局部最优 |

## 4. 多目标进化类（2 种）

| code | 算法 | 论文 | 说明 |
| --- | --- | --- | --- |
| `nsga2` | NSGA-II | — | 非支配排序 + 拥挤距离，同时优化精度(↑)与参数量(↓)，输出 Pareto 前沿 |
| `moead` | MOEA/D | — | 分解为多个单目标子问题，Tchebycheff 聚合 + 邻域协作进化，输出 Pareto 前沿 |

> 多目标结果在对比页以 Pareto 前沿 / 平行坐标图展示（`analysis/pareto.py`）。

## 5. 贝叶斯优化 / 神经预测器类（3 种）

| code | 算法 | 论文 | 说明 |
| --- | --- | --- | --- |
| `gp_bo` | GP-BO | — | 高斯过程代理拟合已评估架构，EI 采集函数在随机+变异候选池选点迭代。支持重训、BO 候选柱状图 |
| `bananas` | BANANAS | [arXiv:1910.11858](https://arxiv.org/abs/1910.11858) | MLP 集成神经预测器 + 变异式采集优化：初始随机集训练预测器，每轮按预测均值最大化选点评估 |
| `npenas` | NPENAS | [arXiv:2003.12857](https://arxiv.org/abs/2003.12857) | 神经预测器引导进化：集成预测器给种群打分，锦标赛选父代交叉变异，真实评估后精英保留 |

## 6. 随机基线类（2 种）

| code | 算法 | 论文 | 说明 |
| --- | --- | --- | --- |
| `rsps` | RSPS | — | 随机搜索 + 参数共享：预热超网后随机采样多个 Genotype，用共享权重在验证集评估取最优。DARTS 空间上的标准 baseline |
| `random_search` | Random Search | — | 纯随机采样评估，无进化/变异策略，用于衡量其他算法的增益 |

## 7. 零成本代理（免训练，4 种）

无需训练（部分仅需单 batch 前向/反传），秒级~分钟级为候选架构打分排序。**分数非精度**，支持重训验证与架构图。

| code | 算法 | 论文 | 打分原理 |
| --- | --- | --- | --- |
| `synflow` | SynFlow | [arXiv:2006.05467](https://arxiv.org/abs/2006.05467) | 全 1 输入迭代保持突触流，sum\|grad*weight\| |
| `naswot` | NASWOT | [arXiv:2006.04647](https://arxiv.org/abs/2006.04647) | 单 batch ReLU 二值激活码，各层 Hamming 距离核矩阵 logdet 之和 |
| `snip` | SNIP | [arXiv:1810.02340](https://arxiv.org/abs/1810.02340) | 单 batch 损失反传，连接敏感度 sum\|grad*weight\| |
| `grasp` | GraSP | [arXiv:2002.07376](https://arxiv.org/abs/2002.07376) | 单 batch Hessian-梯度积，梯度流保持能力 -sum(weight*Hg) |

## 数据集支持（20 个）

注册表：`backend/plugins/nas/datasets/`。`init` 默认只种子 MNIST 与 CIFAR-10，其余在「数据集管理」登记后使用。

| 分组 | code | 获取方式 |
| --- | --- | --- |
| 默认预置 | `mnist` `cifar10` | 路径留空自动下载 |
| 自动下载公共集 | `cifar100` `fashion_mnist` `kmnist` `emnist` `svhn` `stl10` `tiny_imagenet` `food101` `oxford_pets` `dtd` `stanford_cars` `fgvc_aircraft` `places365`(small 版) | 首次训练自动下载 |
| 需本地数据 | `imagenet1k` `imagenet100` `imagenet10` | 必须配置 `path`（含 `train/` 与 `val/` 或 `test/`） |
| 需手动下载 | `imagenet16_120` | 下载 NAS-Bench-201 数据包中的 ImageNet16 目录，按错误提示放置并校验 MD5 |
| 自定义 | `imagefolder`（或 `imagefolder_xxx`） | `path` 指向 `{path}/train/<类名>/` 与 `{path}/test/<类名>/`（或 `val/`） |

## 重训规模说明

搜索期常用小网络（如 8 通道/4 层）加速；`paper` 档重训使用 36 通道/20 层评估派生架构，与搜索 `init_channels/layers` 不同属正常设计。平台校验重训规模**不得小于**搜索规模（`validation.py`），未显式提交时自动继承搜索值。

## 接入新算法

见 [add-algorithm.md](add-algorithm.md)：界面创建自动脚手架，或 `python manage.py nas_scaffold my_algo`；第三方包可用 `entry_points` 注册，无需 fork。