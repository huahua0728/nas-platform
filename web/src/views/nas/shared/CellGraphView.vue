<template>
	<div v-if="hasGraph" class="cell-graph-view">
		<div v-if="title" class="cell-graph-view__title">{{ title }}</div>
		<div class="cell-graph-view__grid" :class="{ 'cell-graph-view__grid--single': cells.length === 1 }">
			<div v-for="cell in cells" :key="cell.title" class="cell-graph-view__cell">
				<svg
					class="cell-graph-view__svg"
					:viewBox="`0 0 ${CELL_W} ${CELL_H}`"
					preserveAspectRatio="xMidYMid meet"
				>
					<rect
						x="1"
						y="1"
						:width="CELL_W - 2"
						:height="CELL_H - 2"
						rx="16"
						class="cell-bg"
					/>
					<text :x="CELL_W / 2" y="28" text-anchor="middle" class="cell-title">{{ cell.title }}</text>

					<path
						v-for="(edge, idx) in cell.edges"
						:key="`edge-${idx}`"
						:d="edge.path"
						class="cell-edge"
						marker-end="url(#cell-arrow)"
					/>
					<text
						v-for="(label, idx) in cell.labels"
						:key="`label-${idx}`"
						:x="label.x"
						:y="label.y"
						text-anchor="middle"
						class="cell-op-label"
					>
						{{ label.text }}
					</text>

					<g v-for="node in cell.nodes" :key="node.id">
						<ellipse
							:cx="node.x"
							:cy="node.y"
							:rx="node.rx"
							:ry="node.ry"
							:class="['cell-node', `cell-node--${node.kind}`]"
						/>
						<text :x="node.x" :y="node.y + 1" text-anchor="middle" dominant-baseline="middle" class="cell-node-label">
							{{ node.label }}
						</text>
					</g>
				</svg>
			</div>
		</div>
		<svg width="0" height="0" aria-hidden="true">
			<defs>
				<marker id="cell-arrow" markerWidth="8" markerHeight="8" refX="7" refY="4" orient="auto">
					<path d="M0,0 L8,4 L0,8 Z" class="cell-arrow-head" />
				</marker>
			</defs>
		</svg>
	</div>
</template>

<script lang="ts" setup>
import { computed } from 'vue';
import { alphasToGenotype, type DiscreteGenotype } from '../task/arch';
import type { GenotypeDict } from '../task/types';

const CELL_W = 640;
const CELL_H = 480;

const props = withDefaults(
	defineProps<{
		genotype?: GenotypeDict | DiscreteGenotype | Record<string, unknown> | null;
		alphas?: Record<string, unknown> | null;
		title?: string;
		showReduce?: boolean;
	}>(),
	{
		showReduce: true,
	},
);

type NodeLayout = {
	id: string;
	x: number;
	y: number;
	rx: number;
	ry: number;
	label: string;
	kind: 'input' | 'node' | 'concat';
};

type RenderedCell = {
	title: string;
	nodes: NodeLayout[];
	edges: { path: string }[];
	labels: { x: number; y: number; text: string }[];
};

const resolvedGenotype = computed<DiscreteGenotype | null>(() => {
	if (props.alphas) return alphasToGenotype(props.alphas);
	const g = props.genotype as GenotypeDict | DiscreteGenotype | null | undefined;
	if (!g?.normal?.length) return null;
	if ('normal_concat' in g && g.normal_concat) {
		return g as DiscreteGenotype;
	}
	return {
		normal: g.normal,
		normal_concat: (g as GenotypeDict).normal_concat || [2, 3, 4, 5],
		reduce: g.reduce || [],
		reduce_concat: (g as GenotypeDict).reduce_concat || [2, 3, 4, 5],
	};
});

const hasGraph = computed(() => !!resolvedGenotype.value?.normal?.length);

const nodeLayout = (): Record<string, NodeLayout> => ({
	in0: { id: 'in0', x: 95, y: CELL_H * 0.3, rx: 58, ry: 28, label: 'c(k-2)', kind: 'input' },
	in1: { id: 'in1', x: 95, y: CELL_H * 0.72, rx: 58, ry: 28, label: 'c(k-1)', kind: 'input' },
	concat: { id: 'concat', x: CELL_W - 95, y: CELL_H * 0.51, rx: 62, ry: 30, label: 'concat', kind: 'concat' },
	'0': { id: '0', x: CELL_W * 0.52, y: CELL_H * 0.2, rx: 34, ry: 26, label: '0', kind: 'node' },
	'1': { id: '1', x: CELL_W * 0.52, y: CELL_H * 0.4, rx: 34, ry: 26, label: '1', kind: 'node' },
	'2': { id: '2', x: CELL_W * 0.52, y: CELL_H * 0.6, rx: 34, ry: 26, label: '2', kind: 'node' },
	'3': { id: '3', x: CELL_W * 0.52, y: CELL_H * 0.8, rx: 34, ry: 26, label: '3', kind: 'node' },
});

const sourceKey = (from: number) => {
	if (from === 0) return 'in0';
	if (from === 1) return 'in1';
	return String(from - 2);
};

const borderPoint = (cx: number, cy: number, rx: number, ry: number, tx: number, ty: number) => {
	const dx = tx - cx;
	const dy = ty - cy;
	if (dx === 0 && dy === 0) return { x: cx, y: cy };
	const k = 1 / Math.sqrt((dx * dx) / (rx * rx) + (dy * dy) / (ry * ry));
	return { x: cx + dx * k, y: cy + dy * k };
};

const edgePath = (x1: number, y1: number, x2: number, y2: number, amp = 0) => {
	if (!amp) return `M ${x1} ${y1} L ${x2} ${y2}`;
	const dx = x2 - x1;
	const dy = y2 - y1;
	const len = Math.hypot(dx, dy) || 1;
	const px = -dy / len;
	const py = dx / len;
	const parts = [`M ${x1} ${y1}`];
	for (let i = 1; i <= 24; i++) {
		const t = i / 24;
		const bx = x1 + dx * t + px * Math.sin(Math.PI * t) * amp;
		const by = y1 + dy * t + py * Math.sin(Math.PI * t) * amp;
		parts.push(`L ${bx} ${by}`);
	}
	return parts.join(' ');
};

const renderCell = (title: string, edges: { op: string; from: number }[], concat: number[]): RenderedCell => {
	const nodesMap = nodeLayout();
	const renderedEdges: { path: string }[] = [];
	const labels: { x: number; y: number; text: string }[] = [];
	const pairCount: Record<string, number> = {};
	const pairSeen: Record<string, number> = {};

	const connect = (srcKey: string, tgtKey: string, op: string) => {
		const sn = nodesMap[srcKey];
		const tn = nodesMap[tgtKey];
		if (!sn || !tn) return;
		const start = borderPoint(sn.x, sn.y, sn.rx, sn.ry, tn.x, tn.y);
		const end = borderPoint(tn.x, tn.y, tn.rx, tn.ry, sn.x, sn.y);
		const srcIdx = srcKey === 'in0' || srcKey === 'in1' ? -1 : Number(srcKey);
		const tgtIdx = tgtKey === 'concat' ? 99 : Number(tgtKey);
		const amp =
			srcIdx >= 0 && tgtIdx >= 0 && tgtIdx - srcIdx >= 2 ? -55 : 0;
		renderedEdges.push({ path: edgePath(start.x, start.y, end.x, end.y, amp) });
		if (!op) return;
		const pairKey = `${srcKey}-${tgtKey}`;
		pairCount[pairKey] = (pairCount[pairKey] || 0) + 1;
	};

	edges.forEach((edge, k) => {
		const src = sourceKey(edge.from);
		const tgt = String(Math.floor(k / 2));
		connect(src, tgt, edge.op);
		const pairKey = `${src}-${tgt}`;
		const idx = pairSeen[pairKey] || 0;
		pairSeen[pairKey] = idx + 1;
		const sn = nodesMap[src];
		const tn = nodesMap[tgt];
		if (sn && tn && edge.op) {
			const mx = (sn.x + tn.x) / 2;
			const my = (sn.y + tn.y) / 2;
			const off = (idx - ((pairCount[pairKey] || 1) - 1) / 2) * 18;
			labels.push({ x: mx, y: my + off, text: edge.op });
		}
	});

	concat.forEach((n) => connect(String(n - 2), 'concat', ''));

	return {
		title,
		nodes: Object.values(nodesMap),
		edges: renderedEdges,
		labels,
	};
};

const cells = computed(() => {
	const g = resolvedGenotype.value;
	if (!g) return [] as RenderedCell[];
	const list: RenderedCell[] = [renderCell('Normal Cell', g.normal, g.normal_concat || [2, 3, 4, 5])];
	if (props.showReduce && g.reduce?.length) {
		list.push(renderCell('Reduction Cell', g.reduce, g.reduce_concat || [2, 3, 4, 5]));
	}
	return list;
});
</script>

<style scoped lang="scss">
.cell-graph-view {
	&__title {
		font-size: 14px;
		font-weight: 600;
		margin-bottom: 10px;
		color: var(--el-text-color-primary);
	}

	&__grid {
		display: grid;
		grid-template-columns: repeat(2, minmax(0, 1fr));
		gap: 12px;

		&--single {
			grid-template-columns: minmax(0, 1fr);
		}
	}

	&__cell {
		border: 1px solid var(--el-border-color-lighter);
		border-radius: 10px;
		background: var(--el-fill-color-lighter);
		padding: 8px;
	}

	&__svg {
		width: 100%;
		height: auto;
		display: block;
	}
}

.cell-bg {
	fill: #ecf0f5;
	stroke: #b4b9c3;
	stroke-width: 2;
}

.cell-title {
	font-size: 16px;
	font-weight: 600;
	fill: #1e1e1e;
}

.cell-edge {
	fill: none;
	stroke: #646464;
	stroke-width: 2;
}

.cell-arrow-head {
	fill: #646464;
}

.cell-node {
	stroke: #5a5f69;
	stroke-width: 2;

	&--input {
		fill: #b2d8f0;
	}

	&--node {
		fill: #c6e4c6;
	}

	&--concat {
		fill: #fad6a0;
	}
}

.cell-node-label {
	font-size: 14px;
	fill: #1e1e1e;
	pointer-events: none;
}

.cell-op-label {
	font-size: 11px;
	fill: #303133;
	paint-order: stroke;
	stroke: #fff;
	stroke-width: 3;
}
</style>
