import type { NasMetric } from './types';
import type { ParetoPoint } from './pareto';

/** 从 RL/多目标 NAS 搜索指标提取 (参数量, 验证准确率) 候选点 */
export function extractMultiObjectiveSearchPoints(metrics: NasMetric[]): ParetoPoint[] {
	const rows = (metrics || []).filter(
		(m) =>
			(m.phase || 'search') === 'search' &&
			m.val_acc != null &&
			m.extra?.params_m != null &&
			(m.extra?.phase === 'controller' || m.extra?.controller_step != null),
	);
	return rows.map((m, index) => ({
		id: index,
		task_name: `step ${m.extra?.controller_step ?? m.epoch ?? index + 1}`,
		best_acc: Number(m.val_acc),
		params_m: Number(m.extra?.params_m),
		flops_m: m.extra?.flops_m != null ? Number(m.extra.flops_m) : null,
	}));
}

export function hasMultiObjectiveSearchPoints(metrics: NasMetric[]): boolean {
	return extractMultiObjectiveSearchPoints(metrics).length >= 2;
}
