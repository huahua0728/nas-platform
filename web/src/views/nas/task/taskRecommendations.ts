/** 创建任务推荐组合模板 */

import type { SearchPreset } from './presets';

export type TaskRecommendation = {
	id: string;
	title: string;
	subtitle: string;
	description: string;
	algorithmCode: string;
	datasetCode: string;
	preset: SearchPreset;
	icon: string;
	etaHint?: string;
};

export const TASK_RECOMMENDATIONS: TaskRecommendation[] = [
	{
		id: 'cifar-darts-quick',
		title: '新手推荐',
		subtitle: 'CIFAR-10 + DARTS',
		description: '平台默认入门路径, quick 档快速验证搜索与重训链路',
		algorithmCode: 'darts',
		datasetCode: 'cifar10',
		preset: 'quick',
		icon: '🚀',
		etaHint: '约 20–40 分钟',
	},
	{
		id: 'mnist-darts-quick',
		title: '极速调试',
		subtitle: 'MNIST + DARTS',
		description: '小数据集 + quick 档, 适合 CPU 环境或功能冒烟',
		algorithmCode: 'darts',
		datasetCode: 'mnist',
		preset: 'quick',
		icon: '⚡',
		etaHint: '约 10–20 分钟',
	},
	{
		id: 'cifar-snas-quick',
		title: '可微分对比',
		subtitle: 'CIFAR-10 + SNAS',
		description: '与 DARTS 同搜索空间, 体验 Gumbel-Softmax 离散化搜索',
		algorithmCode: 'snas',
		datasetCode: 'cifar10',
		preset: 'quick',
		icon: '🧬',
		etaHint: '约 20–40 分钟',
	},
	{
		id: 'cifar-rsps-quick',
		title: '采样搜索',
		subtitle: 'CIFAR-10 + RSPS',
		description: '随机架构采样 + 验证评估, 可观察采样柱状图与 Top 架构',
		algorithmCode: 'rsps',
		datasetCode: 'cifar10',
		preset: 'quick',
		icon: '🎲',
		etaHint: '约 15–30 分钟',
	},
];
