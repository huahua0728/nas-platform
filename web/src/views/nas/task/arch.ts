/** DARTS 架构演化: alpha 离散化与指标检测 */

/** 搜索期指标是否含 DARTS alpha 快照(有数据才展示架构演化面板) */
export function hasDartsAlphaMetrics(metrics: any[]): any[] {
	return (metrics || []).filter((m: any) => (m.phase || 'search') === 'search' && m.extra?.alphas?.normal);
}

/** 每个中间节点留 2 条最强入边, 每条边取除 none 外概率最大的算子 */

export type GeneEdge = { op: string; from: number };
export type DiscreteGenotype = {
	normal: GeneEdge[];
	normal_concat: number[];
	reduce: GeneEdge[];
	reduce_concat: number[];
};

const DEFAULT_OPS = ['none', 'max_pool_3x3', 'avg_pool_3x3', 'skip_connect', 'sep_conv_3x3', 'sep_conv_5x5', 'dil_conv_3x3', 'dil_conv_5x5'];

export function parseAlphaMatrix(weights: number[][], ops: string[] = DEFAULT_OPS, steps = 4): GeneEdge[] {
	const noneIdx = ops.indexOf('none');
	const gene: GeneEdge[] = [];
	let n = 2;
	let start = 0;
	for (let i = 0; i < steps; i++) {
		const block = weights.slice(start, start + n);
		const score = (src: number) => {
			const row = block[src] || [];
			let best = -1e9;
			row.forEach((v, k) => {
				if (k !== noneIdx) best = Math.max(best, v);
			});
			return best;
		};
		const edges = Array.from({ length: i + 2 }, (_, src) => src).sort((a, b) => score(b) - score(a)).slice(0, 2);
		for (const src of edges) {
			const row = block[src] || [];
			let best = -1;
			row.forEach((v, k) => {
				if (k === noneIdx) return;
				if (best < 0 || v > row[best]) best = k;
			});
			gene.push({ op: ops[best] || 'none', from: src });
		}
		start += n;
		n += 1;
	}
	return gene;
}

export function alphasToGenotype(alphas: any): DiscreteGenotype | null {
	if (alphas?.genotype?.normal && alphas?.genotype?.reduce) return alphas.genotype;
	if (!alphas?.normal || !alphas?.reduce) return null;
	const ops = alphas.ops || DEFAULT_OPS;
	return {
		normal: parseAlphaMatrix(alphas.normal, ops),
		normal_concat: [2, 3, 4, 5],
		reduce: parseAlphaMatrix(alphas.reduce, ops),
		reduce_concat: [2, 3, 4, 5],
	};
}

export function fromNodeLabel(src: number) {
	if (src === 0) return 'c(k-2)';
	if (src === 1) return 'c(k-1)';
	return `节点${src - 2}`;
}

export function groupGeneByNode(edges: GeneEdge[], steps = 4) {
	const nodes: { node: number; edges: GeneEdge[] }[] = [];
	for (let i = 0; i < steps; i++) {
		nodes.push({ node: i, edges: edges.slice(i * 2, i * 2 + 2) });
	}
	return nodes;
}

export function genotypePlainText(g: DiscreteGenotype) {
	const line = (edges: GeneEdge[]) =>
		groupGeneByNode(edges)
			.map((n) => `  节点${n.node}: ` + n.edges.map((e) => `${e.op} ← ${fromNodeLabel(e.from)}`).join(' | '))
			.join('\n');
	return `Normal Cell\n${line(g.normal)}\nReduce Cell\n${line(g.reduce)}`;
}
