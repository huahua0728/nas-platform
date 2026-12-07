import { computeParetoFrontier } from './pareto';
import { isZeroCostResult } from './sampleMetrics';

type CompareResultRow = {
	id: number;
	task_name: string;
	algorithm_name?: string;
	dataset_name?: string;
	result?: {
		best_acc?: number | null;
		eval_best_acc?: number | null;
		params_m?: number | null;
		flops_m?: number | null;
		result_payload?: { score_name?: string } | null;
	} | null;
};

/** 零成本代理任务的 best_acc 是代理分数(非精度), 不参与精度类结论 */
const isZeroCost = (r: CompareResultRow) => isZeroCostResult(r.result);

function pickBest<T extends CompareResultRow>(
	rows: T[],
	key: 'eval_best_acc' | 'best_acc' | 'params_m' | 'flops_m',
	higherBetter: boolean,
): T | null {
	const valid = rows.filter((r) => r.result?.[key] != null);
	if (!valid.length) return null;
	return valid.reduce((best, row) => {
		const val = row.result![key] as number;
		const bestVal = best.result![key] as number;
		return higherBetter ? (val > bestVal ? row : best) : val < bestVal ? row : best;
	});
}

export function buildCompareConclusions(rows: CompareResultRow[]): string[] {
	if (!rows.length) return [];
	const lines: string[] = [];
	const withRetrain = rows.filter((r) => r.result?.eval_best_acc != null);
	const accRows = rows.filter((r) => !isZeroCost(r));
	const bestEval = pickBest(withRetrain.length ? withRetrain : accRows, 'eval_best_acc', true);
	const bestSearch = pickBest(accRows, 'best_acc', true);
	const lightest = pickBest(rows, 'params_m', false);
	const efficient = pickBest(rows, 'flops_m', false);

	if (bestEval) {
		const metric = bestEval.result?.eval_best_acc != null ? '重训测试集' : '搜索验证集';
		const acc = bestEval.result?.eval_best_acc ?? bestEval.result?.best_acc;
		lines.push(
			`精度最高: 「${bestEval.task_name}」(${bestEval.algorithm_name}/${bestEval.dataset_name}), ${metric} ${acc}%`,
		);
	}
	if (bestSearch && bestSearch.id !== bestEval?.id) {
		lines.push(`搜索阶段最优: 「${bestSearch.task_name}」, 超网验证 ${bestSearch.result?.best_acc}%`);
	}
	if (lightest) {
		lines.push(`参数量最小: 「${lightest.task_name}」, ${lightest.result?.params_m}M`);
	}
	if (efficient && efficient.id !== lightest?.id) {
		lines.push(`计算量最小: 「${efficient.task_name}」, ${efficient.result?.flops_m} MFLOPs`);
	}

	const paretoInput = rows
		.filter((r) => r.result && (r.result.eval_best_acc != null || (!isZeroCost(r) && r.result.best_acc != null)))
		.map((r) => ({
			id: r.id,
			task_name: r.task_name,
			eval_best_acc: r.result?.eval_best_acc,
			best_acc: isZeroCost(r) ? null : r.result?.best_acc,
			params_m: r.result?.params_m,
			flops_m: r.result?.flops_m,
		}));
	if (paretoInput.length >= 2) {
		const { paretoIds } = computeParetoFrontier(paretoInput);
		const names = rows.filter((r) => paretoIds.has(r.id)).map((r) => r.task_name);
		if (names.length) {
			lines.push(`Pareto 非支配解 (${names.length} 个): ${names.join('、')}`);
		}
	}
	return lines;
}

export function buildCompareSummaryText(rows: CompareResultRow[]): string {
	const header = `NAS 多任务对比报告\n任务数: ${rows.length}\n生成时间: ${new Date().toLocaleString()}\n`;
	const conclusions = buildCompareConclusions(rows).map((l) => `• ${l}`).join('\n');
	const table = rows
		.map((r) => {
			const res = r.result || {};
			return [
				r.task_name,
				r.algorithm_name,
				r.dataset_name,
				res.best_acc ?? '-',
				res.eval_best_acc ?? '未重训',
				res.params_m ?? '-',
				res.flops_m ?? '-',
			].join('\t');
		})
		.join('\n');
	return `${header}\n【结论】\n${conclusions || '暂无'}\n\n【明细】\n任务\t算法\t数据集\t搜索acc(零成本为代理分数)\t重训acc\t参数量M\tFLOPsM\n${table}`;
}
