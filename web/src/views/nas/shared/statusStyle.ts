/** 任务状态展示: tag 类型与中文标签 */

export const TASK_STATUS_DICT = [
	{ value: 'pending', label: '排队中', color: 'info', tagType: 'info' },
	{ value: 'running', label: '运行中', color: 'primary', tagType: 'primary' },
	{ value: 'success', label: '成功', color: 'success', tagType: 'success' },
	{ value: 'failed', label: '失败', color: 'danger', tagType: 'danger' },
	{ value: 'cancelled', label: '已取消', color: 'warning', tagType: 'warning' },
] as const;

export function taskStatusLabel(status?: string): string {
	return TASK_STATUS_DICT.find((d) => d.value === status)?.label || status || '-';
}

export function taskStatusTagType(status?: string): string {
	return TASK_STATUS_DICT.find((d) => d.value === status)?.tagType || 'info';
}

export function isActiveTaskStatus(status?: string): boolean {
	return status === 'pending' || status === 'running';
}

export const ALGORITHM_CATEGORY_LABELS: Record<string, string> = {
	differentiable: '可微分搜索',
	evolutionary: '进化搜索',
	bayesian: '贝叶斯优化',
	predictor: '预测器搜索',
	one_shot: '一次性/超网',
	reinforcement: '强化学习',
	rl: '强化学习', // 历史误填兼容
	zero_cost: '零成本代理',
	other: '其他',
};

export const ALGORITHM_CATEGORY_OPTIONS = Object.entries(ALGORITHM_CATEGORY_LABELS).map(([value, label]) => ({
	value,
	label,
}));
