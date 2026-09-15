/** Pareto 前沿: Acc↑, Params↓, FLOPs↓ */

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

type MetricTuple = [number, number, number];

function metricTuple(p: ParetoPoint): MetricTuple | null {
	const acc = p.eval_best_acc ?? p.best_acc;
	if (acc == null) return null;
	return [Number(acc), Number(p.params_m ?? 0), Number(p.flops_m ?? 0)];
}

function dominates(a: MetricTuple, b: MetricTuple): boolean {
	const betterOrEqual = a[0] >= b[0] && a[1] <= b[1] && a[2] <= b[2];
	const strictly = a[0] > b[0] || a[1] < b[1] || a[2] < b[2];
	return betterOrEqual && strictly;
}

export function computeParetoFrontier(points: ParetoPoint[]) {
	const enriched = points
		.map((p) => ({ p, m: metricTuple(p) }))
		.filter((x): x is { p: ParetoPoint; m: MetricTuple } => x.m != null);

	const paretoIds = new Set<number>();
	const frontier: ParetoPoint[] = [];

	enriched.forEach(({ p, m }, i) => {
		const dominated = enriched.some(({ m: other }, j) => i !== j && dominates(other, m));
		if (!dominated) {
			frontier.push(p);
			const id = p.id ?? p.task_id;
			if (id != null) paretoIds.add(id);
		}
	});

	return { frontier, paretoIds };
}

export function toParetoScatterSeries(
	rows: ParetoPoint[],
	paretoIds: Set<number>,
	xKey: 'params_m' | 'flops_m',
) {
	return rows
		.filter((r) => (r.eval_best_acc ?? r.best_acc) != null && r[xKey] != null)
		.map((r) => {
			const id = r.id ?? r.task_id;
			const onFront = id != null && paretoIds.has(id);
			return {
				name: r.task_name || `#${id}`,
				value: [r[xKey], r.eval_best_acc ?? r.best_acc],
				itemStyle: { color: onFront ? '#67c23a' : '#409eff' },
				symbolSize: onFront ? 14 : 8,
			};
		});
}
