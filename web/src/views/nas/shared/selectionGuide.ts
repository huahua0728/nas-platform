import { filterDatasetsForAlgorithm, isDatasetCompatibleWithAlgorithm } from './datasetCompat';
import { ALGORITHM_CATEGORY_LABELS } from './statusStyle';
import { TASK_RECOMMENDATIONS } from '../task/taskRecommendations';

export type AlgorithmGuideRow = {
	id: number;
	code: string;
	name: string;
	category: string;
	categoryLabel: string;
	status: boolean;
	compatibleCount: number;
	compatibleDatasets: string[];
	bestEvalAcc: number | null;
	bestTaskId: number | null;
	searchCostLabel: string;
	recommendationHint?: string;
	paper?: string | null;
};

export type DatasetGuideRow = {
	id: number;
	code: string;
	name: string;
	taskType: string;
	compatibleAlgorithmCount: number;
	compatibleAlgorithms: string[];
};

const SEARCH_COST_BY_PRESET: Record<string, string> = {
	quick: '低 (quick)',
	demo: '中 (demo)',
	paper: '高 (paper)',
};

function searchCostLabel(algorithm: any): string {
	const presets: string[] = algorithm.capabilities_normalized?.presets || algorithm.capabilities?.presets || [];
	if (presets.includes('quick')) return SEARCH_COST_BY_PRESET.quick;
	if (presets.includes('demo')) return SEARCH_COST_BY_PRESET.demo;
	if (presets.includes('paper')) return SEARCH_COST_BY_PRESET.paper;
	const category = algorithm.category || '';
	if (category === 'zero_cost') return '极低 (零成本代理)';
	if (category === 'evolutionary') return '高 (进化搜索)';
	if (category === 'reinforcement') return '高 (强化学习)';
	return '中';
}

function recommendationHint(code: string): string | undefined {
	const rec = TASK_RECOMMENDATIONS.find((item) => item.algorithmCode === code);
	if (!rec) return undefined;
	return `${rec.subtitle} · ${rec.etaHint || rec.description}`;
}

/** 从已完成任务统计各算法历史最佳重训精度 */
export function buildAlgorithmBestAccMap(tasks: any[]): Map<string, { acc: number; taskId: number }> {
	const map = new Map<string, { acc: number; taskId: number }>();
	for (const task of tasks) {
		if (task.status !== 'success') continue;
		const code = task.algorithm_code || task.algorithm?.code;
		const acc = task.eval_acc ?? task.result?.eval_best_acc;
		if (!code || acc == null) continue;
		const num = Number(acc);
		if (Number.isNaN(num)) continue;
		const prev = map.get(code);
		if (!prev || num > prev.acc) {
			map.set(code, { acc: num, taskId: task.id });
		}
	}
	return map;
}

export function buildAlgorithmGuideRows(
	algorithms: any[],
	datasets: any[],
	tasks: any[] = [],
): AlgorithmGuideRow[] {
	const enabledDatasets = datasets.filter((d) => d.status !== false);
	const bestMap = buildAlgorithmBestAccMap(tasks);

	return algorithms
		.filter((algo) => algo.status !== false)
		.map((algo) => {
			const compatible = filterDatasetsForAlgorithm(enabledDatasets, algo);
			const best = bestMap.get(algo.code);
			return {
				id: algo.id,
				code: algo.code,
				name: algo.name || algo.code,
				category: algo.category || 'other',
				categoryLabel: ALGORITHM_CATEGORY_LABELS[algo.category || ''] || algo.category || '其他',
				status: algo.status !== false,
				compatibleCount: compatible.length,
				compatibleDatasets: compatible.map((d) => d.name || d.code),
				bestEvalAcc: best?.acc ?? null,
				bestTaskId: best?.taskId ?? null,
				searchCostLabel: searchCostLabel(algo),
				recommendationHint: recommendationHint(algo.code),
				paper: algo.paper,
			};
		})
		.sort((a, b) => a.category.localeCompare(b.category) || a.name.localeCompare(b.name));
}

export function buildDatasetGuideRows(algorithms: any[], datasets: any[]): DatasetGuideRow[] {
	const enabledAlgorithms = algorithms.filter((a) => a.status !== false);
	return datasets
		.filter((ds) => ds.status !== false)
		.map((ds) => {
			const compatible = enabledAlgorithms.filter((algo) => isDatasetCompatibleWithAlgorithm(ds, algo));
			return {
				id: ds.id,
				code: ds.code,
				name: ds.name || ds.code,
				taskType: ds.task_type || '-',
				compatibleAlgorithmCount: compatible.length,
				compatibleAlgorithms: compatible.map((a) => a.name || a.code),
			};
		})
		.sort((a, b) => a.name.localeCompare(b.name));
}

export function countCompatibleDatasets(algorithm: any, datasets: any[]): number {
	return filterDatasetsForAlgorithm(
		datasets.filter((d) => d.status !== false),
		algorithm,
	).length;
}

export function countCompatibleAlgorithms(dataset: any, algorithms: any[]): number {
	return algorithms.filter(
		(a) => a.status !== false && isDatasetCompatibleWithAlgorithm(dataset, a),
	).length;
}
