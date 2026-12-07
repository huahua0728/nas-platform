/** 对比页平行坐标图: 从任务参数与结果中提取维度 */

import { isZeroCostResult } from './sampleMetrics';
import type { NasResult, NasTask } from './types';

export type CompareParallelRow = NasTask & {
	params?: Record<string, unknown>;
	result?: NasResult | null;
};

export type ParallelAxisDef = {
	key: string;
	label: string;
	source: 'param' | 'result';
	min?: number;
	max?: number;
	inverse?: boolean;
};

const PARAM_CANDIDATES: { key: string; label: string }[] = [
	{ key: 'epochs', label: '搜索轮次' },
	{ key: 'warmup_epochs', label: '预热轮次' },
	{ key: 'num_samples', label: '采样数' },
	{ key: 'init_channels', label: '初始通道' },
	{ key: 'layers', label: '层数' },
	{ key: 'batch_size', label: '批大小' },
	{ key: 'learning_rate', label: '学习率' },
	{ key: 'arch_learning_rate', label: '架构LR' },
	{ key: 'num_cycles', label: '进化轮数' },
];

const RESULT_CANDIDATES: { key: string; label: string; inverse?: boolean }[] = [
	{ key: 'best_acc', label: '搜索acc(%)' },
	{ key: 'eval_best_acc', label: '重训acc(%)' },
	{ key: 'params_m', label: '参数量(M)', inverse: true },
	{ key: 'flops_m', label: 'FLOPs(M)', inverse: true },
];

const isNumeric = (v: unknown): v is number => {
	if (v === null || v === undefined || v === '') return false;
	const n = Number(v);
	return Number.isFinite(n);
};

const readValue = (row: CompareParallelRow, axis: ParallelAxisDef): number | null => {
	// 零成本代理的 best_acc 是代理分数, 与精度不同量纲, 不参与搜索acc轴
	if (axis.key === 'best_acc' && isZeroCostResult(row.result)) return null;
	const raw = axis.source === 'param' ? row.params?.[axis.key] : row.result?.[axis.key as keyof NasResult];
	return isNumeric(raw) ? Number(raw) : null;
};

export function buildParallelAxes(rows: CompareParallelRow[]): ParallelAxisDef[] {
	if (rows.length < 2) return [];
	const axes: ParallelAxisDef[] = [];

	for (const item of PARAM_CANDIDATES) {
		const values = rows.map((r) => readValue(r, { ...item, source: 'param' })).filter((v) => v != null) as number[];
		if (values.length >= 2 && new Set(values).size > 1) {
			axes.push({ key: item.key, label: item.label, source: 'param' });
		}
	}
	for (const item of RESULT_CANDIDATES) {
		const values = rows.map((r) => readValue(r, { ...item, source: 'result' })).filter((v) => v != null) as number[];
		if (values.length >= 2) {
			axes.push({
				key: item.key,
				label: item.label,
				source: 'result',
				inverse: item.inverse,
			});
		}
	}
	return axes.slice(0, 8);
}

export function buildParallelSeries(rows: CompareParallelRow[], axes: ParallelAxisDef[]) {
	return rows.map((row) => ({
		name: row.task_name,
		values: axes.map((axis) => readValue(row, axis)),
	}));
}

export function hasParallelData(rows: CompareParallelRow[]): boolean {
	return buildParallelAxes(rows).length >= 3;
}
