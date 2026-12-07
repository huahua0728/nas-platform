# -*- coding: utf-8 -*-
"""内置算法描述(算法管理「描述」列 / 表单, 最长 255 字符)"""

ALGORITHM_DESCRIPTIONS = {
    "darts": (
        "可微分架构搜索: 在 DARTS 超网上用梯度下降联合优化结构与权重, 输出 Genotype。"
        "支持搜索/重训/架构演化图/ONNX 导出。"
    ),
    "pcdarts": (
        "部分连接可微分搜索(PC-DARTS): DARTS 的内存高效改进版。"
        "部分连接(每节点只采样 k 个前驱) + 边归一化(beta 参数), 显著降低显存占用。"
        "与 DARTS 共用 Genotype 搜索空间、重训与架构可视化。"
    ),
    "drnas": (
        "Dirichlet 可微分搜索(DrNAS): 用 Dirichlet 分布替代 softmax 采样架构权重。"
        "解决 DARTS 搜索-评估性能差距问题, 支持渐进式锐化帮助收敛到离散架构。"
        "与 DARTS 共用 Genotype 搜索空间、重训与架构可视化。"
    ),
    "snas": (
        "随机可微搜索(SNAS): Gumbel-Softmax 采样离散架构, 单层联合优化权重与架构参数。"
        "与 DARTS 共用 Genotype 搜索空间、重训与架构可视化。"
    ),
    "rsps": (
        "随机搜索+参数共享(RSPS): DARTS 搜索空间上的 baseline。"
        "预热超网共享权重后, 随机采样多个 Genotype 并用共享权重在验证集评估, 取最优。"
        "支持重训、采样柱状图, 可与 DARTS 做 Baseline 对比。"
    ),
    "re": (
        "正则化进化(RE): 在 DARTS Genotype 搜索空间上做 FIFO 种群进化。"
        "初始化种群后, 每轮取最老个体变异得到子代并评估入队, 迭代改进架构。"
        "支持重训、进化候选柱状图, 可与 RSPS 对比。"
    ),
    "enas": (
        "高效架构搜索(ENAS, Google): RL 控制器 + 超网权重共享。"
        "预热后逐步采样子架构、训练共享权重并以验证精度更新控制器。"
        "支持搜索/重训/架构图, 可与 NASNet 对比。"
    ),
    "nasnet": (
        "NASNet (Google): RL 控制器采样 cell 结构, 每 episode 训练子网络并以验证精度作 reward。"
        "经典强化学习 NAS 代表, 支持搜索/重训/架构图, 可与 ENAS 对比。"
    ),
    "amoebanet": (
        "AmoebaNet (Google): Regularized Evolution + 锦标赛父代选择。"
        "在 DARTS 搜索空间上进化搜索, 与 RE 的 FIFO 策略形成对比, 支持重训与架构图。"
    ),
    "mnasnet": (
        "MnasNet (Google): 多目标 RL 架构搜索, 在精度与参数量/FLOPs 间权衡。"
        "RL 控制器 + 权重共享, 复合 reward 驱动搜索, 支持重训/架构图, 可与 ENAS 对比。"
    ),
    "random_search": (
        "随机搜索(Random Search): 所有 NAS 方法的标准 baseline。"
        "预热超网后纯随机采样 Genotype 并评估, 取最优。无进化/变异策略, 用于衡量其他算法的增益。"
    ),
    "local_search": (
        "局部搜索(Local Search): 从随机初始架构出发, 每轮对当前架构做邻域变异。"
        "若子代更优则替换, 否则保留当前解。简单贪心策略, 易陷入局部最优但实现轻量。"
    ),
    "genetic_algorithm": (
        "遗传算法(GA): 锦标赛选择 + 交叉变异 + 精英保留的经典进化策略。"
        "在 DARTS Genotype 搜索空间上维护种群, 每代选父代交叉变异产生子代替换最差个体。"
    ),
    "nsga2": (
        "NSGA-II: 非支配排序遗传算法, 同时优化精度(↑)与参数量(↓)。"
        "快速非支配排序 + 拥挤距离选择, 输出 Pareto 前沿供多目标决策。"
    ),
    "moead": (
        "MOEA/D: 基于分解的多目标进化算法, 同时优化精度(↑)与参数量(↓)。"
        "将多目标分解为多个单目标子问题, Tchebycheff 聚合 + 邻域协作进化, 输出 Pareto 前沿。"
    ),
    "gp_bo": (
        "高斯过程贝叶斯优化(GP-BO): 预热超网后, 用 GP 代理拟合已评估架构, "
        "EI 采集函数在随机+变异候选池上选点迭代。支持重训、BO 候选柱状图, 可与 Random Search 对比。"
    ),
    "bananas": (
        "BANANAS: MLP 集成神经预测器 + 变异式采集优化的贝叶斯架构搜索。"
        "初始随机集训练预测器, 每轮以预测均值最大化在候选池选点评估。支持重训与候选柱状图。"
    ),
    "npenas": (
        "NPENAS: 神经预测器引导的进化架构搜索。集成预测器给种群打分, "
        "按预测分数锦标赛选父代交叉变异, 真实评估后精英保留。支持重训、进化候选柱状图。"
    ),
    "synflow": (
        "SynFlow: 零成本代理, 无需任何数据与训练。"
        "全 1 输入下迭代保持突触流, 以 sum|grad*weight| 为候选架构打分排序。"
        "分数非精度, 支持重训验证与架构图。"
    ),
    "naswot": (
        "NASWOT: 零成本代理, 无需训练。单 batch 前向收集 ReLU 二值激活码, "
        "以各层 Hamming 距离核矩阵 logdet 之和衡量激活多样性并排序候选架构。"
        "分数非精度, 支持重训验证与架构图。"
    ),
    "snip": (
        "SNIP: 零成本代理, 无需训练。单 batch 损失反传, "
        "以连接敏感度 sum|grad*weight| 为候选架构打分排序。"
        "分数非精度, 支持重训验证与架构图。"
    ),
    "grasp": (
        "GraSP: 零成本代理, 无需训练。单 batch 计算 Hessian-梯度积, "
        "以梯度流保持能力 -sum(weight*Hg) 为候选架构打分排序。"
        "分数非精度, 支持重训验证与架构图。"
    ),
}
