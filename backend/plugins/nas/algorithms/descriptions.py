# -*- coding: utf-8 -*-
"""内置算法描述(算法管理「描述」列 / 表单, 最长 255 字符)"""

ALGORITHM_DESCRIPTIONS = {
    "darts": (
        "可微分架构搜索: 在 DARTS 超网上用梯度下降联合优化结构与权重, 输出 Genotype。"
        "支持搜索/重训/架构演化图/ONNX 导出。"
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
}
