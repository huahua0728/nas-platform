/** Pareto 前沿: 统一最小化 (100/acc, params, flops); 展示仍用准确率(%) */

export type ParetoPoint = {
	id?: number;
	task_id?: number;
	task_name?: string;
	algorithm_name?: string;
	eval_best_acc?: number | null;
	best_acc?: number | null;
	params_m?: number | null;
	flops_m?: number | null;
};

export type ParetoObjective = 'acc' | 'params' | 'flops';

export type ParetoOptions = {
	/** 参与支配判定的目标, 默认三维; 二维散点图应只传与横轴对应的两维 */
	objectives?: ParetoObjective[];
};

/** 准确率(%) 的倒数尺度, 越小表示精度越高 */
export function accMinCost(acc: number): number {
	const a = Math.max(Number(acc), 1e-6);
	return 100 / a;
}

function resolveAcc(p: ParetoPoint): number | null {
	const acc = p.eval_best_acc ?? p.best_acc;
	return acc == null ? null : Number(acc);
}

function costVector(p: ParetoPoint, objectives: ParetoObjective[]): number[] | null {
	const acc = resolveAcc(p);
	const costs: number[] = [];
	for (const obj of objectives) {
		if (obj === 'acc') {
			if (acc == null) return null;
			costs.push(accMinCost(acc));
		} else if (obj === 'params') {
			costs.push(Number(p.params_m ?? 0));
		} else {
			costs.push(Number(p.flops_m ?? 0));
		}
	}
	return costs;
}

function dominatesMin(a: number[], b: number[]): boolean {
	let strictly = false;
	for (let i = 0; i < a.length; i++) {
		if (a[i] > b[i]) return false;
		if (a[i] < b[i]) strictly = true;
	}
	return strictly;
}

export function paretoPointKey(p: ParetoPoint, index: number): string {
	const id = p.id ?? p.task_id;
	return id != null ? String(id) : `idx:${index}`;
}

export function computeParetoFrontier(points: ParetoPoint[], options?: ParetoOptions) {
	const objectives = options?.objectives ?? (['acc', 'params', 'flops'] as ParetoObjective[]);
	const enriched = points
		.map((p, index) => ({ p, index, m: costVector(p, objectives) }))
		.filter((x): x is { p: ParetoPoint; index: number; m: number[] } => x.m != null);

	const paretoIds = new Set<number>();
	const paretoKeys = new Set<string>();
	const frontier: ParetoPoint[] = [];

	enriched.forEach(({ p, m, index }, i) => {
		const dominated = enriched.some(({ m: other }, j) => i !== j && dominatesMin(other, m));
		if (!dominated) {
			frontier.push(p);
			const key = paretoPointKey(p, index);
			paretoKeys.add(key);
			const id = p.id ?? p.task_id;
			if (id != null) paretoIds.add(id);
		}
	});

	return { frontier, paretoIds, paretoKeys };
}

export function toParetoScatterSeries(
	rows: ParetoPoint[],
	paretoKeys: Set<string>,
	xKey: 'params_m' | 'flops_m',
) {
	return rows
		.map((r, index) => ({ r, index }))
		.filter(({ r }) => resolveAcc(r) != null && r[xKey] != null)
		.map(({ r, index }) => {
			const key = paretoPointKey(r, index);
			const onFront = paretoKeys.has(key);
			const id = r.id ?? r.task_id;
			const isTaskSummary = id != null;
			return {
				name: r.task_name || `#${id ?? index}`,
				value: [r[xKey], resolveAcc(r)],
				itemStyle: { color: onFront ? '#67c23a' : isTaskSummary ? '#409eff' : '#c0c4cc' },
				symbolSize: onFront ? (isTaskSummary ? 16 : 10) : isTaskSummary ? 10 : 5,
			};
		});
}

/** 拆成「被支配候选 / 非支配解」两层散点, 避免全量步序被连成一条误导曲线 */
export function splitParetoScatterSeries(
	rows: ParetoPoint[],
	paretoKeys: Set<string>,
	xKey: 'params_m' | 'flops_m',
) {
	const dominated: ReturnType<typeof toParetoScatterSeries> = [];
	const frontier: ReturnType<typeof toParetoScatterSeries> = [];
	for (const item of toParetoScatterSeries(rows, paretoKeys, xKey)) {
		if (item.itemStyle?.color === '#67c23a') frontier.push(item);
		else dominated.push(item);
	}
	return { dominated, frontier };
}

/** 前沿折线: 按横轴升序连接非支配解 (最小化口径下的包络) */
export function toParetoFrontierLine(
	rows: ParetoPoint[],
	paretoKeys: Set<string>,
	xKey: 'params_m' | 'flops_m',
): [number, number][] {
	return rows
		.map((r, index) => ({ r, index, key: paretoPointKey(r, index) }))
		.filter(({ r, key }) => paretoKeys.has(key) && resolveAcc(r) != null && r[xKey] != null)
		.sort((a, b) => Number(a.r[xKey]) - Number(b.r[xKey]))
		.map(({ r }) => [Number(r[xKey]), Number(resolveAcc(r))] as [number, number]);
}
