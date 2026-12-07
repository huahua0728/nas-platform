import { extractMultiObjectiveSearchPoints } from './multiObjectiveSearchPoints';
import { isZeroCostResult } from './sampleMetrics';
import type { ParetoPoint } from './pareto';

export type CompareParetoRow = {
	id: number;
	task_name: string;
	metrics?: unknown[];
	result?: {
		eval_best_acc?: number | null;
		best_acc?: number | null;
		params_m?: number | null;
		flops_m?: number | null;
		result_payload?: { score_name?: string } | null;
	} | null;
};

/** 对比页 Pareto: 各任务汇总点 + (若有) 控制器搜索步候选, 供统一非支配判定 */
export function buildCompareParetoCandidates(rows: CompareParetoRow[]): ParetoPoint[] {
	const out: ParetoPoint[] = [];
	for (const row of rows) {
		const steps = extractMultiObjectiveSearchPoints((row.metrics || []) as any[]);
		for (const step of steps) {
			out.push({
				...step,
				id: undefined,
				task_id: undefined,
				task_name: `${row.task_name} · ${step.task_name ?? 'step'}`,
			});
		}
		if (!row.result) continue;
		// 零成本代理的 best_acc 是代理分数(非精度), 不能当准确率参与 Pareto; 仅重训后可参与
		const zeroCost = isZeroCostResult(row.result);
		if (zeroCost && row.result.eval_best_acc == null) continue;
		if (row.result.eval_best_acc == null && row.result.best_acc == null) continue;
		out.push({
			id: row.id,
			task_id: row.id,
			task_name: `${row.task_name} (汇总)`,
			eval_best_acc: row.result.eval_best_acc,
			best_acc: zeroCost ? null : row.result.best_acc,
			params_m: row.result.params_m,
			flops_m: row.result.flops_m,
		});
	}
	return out;
}
