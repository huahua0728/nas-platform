<template>
	<template v-if="hasAlphas">
		<el-divider content-position="left">架构演化</el-divider>
		<p class="arch-hint">
			可微分架构搜索在每条候选边上维护一组权重(alpha), 搜索过程中逐渐分化, 占优算子更可能被保留。
			快速验证轮次少时权重可能仍较均匀, 属正常现象; 训练轮次增多后曲线会逐渐拉开。
		</p>
		<el-alert
			v-if="alphaBarelyMoved"
			type="info"
			:closable="false"
			show-icon
			class="arch-alert"
			title="当前权重变化尚小, 多为快速验证或训练轮次较少时的正常现象。"
		/>
		<div class="arch-toolbar">
			<el-radio-group v-if="heatView !== 'cell'" v-model="heatCell" size="small">
				<el-radio-button value="normal">normal细胞</el-radio-button>
				<el-radio-button value="reduce">reduce细胞</el-radio-button>
			</el-radio-group>
			<el-radio-group v-model="heatView" size="small">
				<el-radio-button value="cell">本轮离散架构</el-radio-button>
				<el-radio-button value="op">算子权重</el-radio-button>
				<el-radio-button value="edge">各边胜出算子</el-radio-button>
			</el-radio-group>
			<span class="arch-toolbar-hint">{{ heatViewHint }}</span>
		</div>
		<div v-if="heatView === 'cell'" class="cell-panel">
			<div class="cell-epoch-row">
				<span>查看轮次</span>
				<el-slider
					v-model="cellEpoch"
					:min="cellEpochMin"
					:max="cellEpochMax"
					:step="1"
					:marks="cellEpochMarks"
					show-stops
					style="flex: 1; margin: 0 16px"
				/>
				<el-tag size="small">epoch {{ cellEpoch }}</el-tag>
			</div>
			<p class="arch-hint">按离散化规则: 每个中间节点保留最强入边, 每条边取概率最高的候选算子。</p>
			<div v-if="currentDiscrete" class="cell-grid">
				<div v-for="kind in cellKinds" :key="kind.key" class="cell-card">
					<h4>{{ kind.title }}</h4>
					<ul>
						<li v-for="n in groupGeneByNode(currentDiscrete[kind.key])" :key="n.node">
							<span class="node-idx">节点 {{ n.node }}</span>
							<span v-for="(e, i) in n.edges" :key="i" class="edge-chip">
								{{ e.op }} ← {{ fromNodeLabel(e.from) }}
							</span>
						</li>
					</ul>
				</div>
			</div>
			<pre v-if="currentDiscrete" class="cell-text">{{ genotypePlainText(currentDiscrete) }}</pre>
		</div>
		<div v-show="heatView !== 'cell'" ref="heatChartRef" :style="{ height: heatView === 'edge' ? '420px' : '320px' }"></div>
	</template>
</template>

<script lang="ts" setup>
import { ref, computed, watch, nextTick } from 'vue';
import * as echarts from 'echarts';
import { alphasToGenotype, fromNodeLabel, genotypePlainText, groupGeneByNode, hasDartsAlphaMetrics } from './arch';

const props = defineProps<{ metrics: any[] }>();

const heatChartRef = ref<HTMLElement>();
let heatChart: echarts.ECharts | null = null;
const heatCell = ref<'normal' | 'reduce'>('normal');
const heatView = ref<'cell' | 'op' | 'edge'>('cell');
const cellEpoch = ref(1);
const cellKinds = [
	{ key: 'normal' as const, title: 'Normal Cell' },
	{ key: 'reduce' as const, title: 'Reduce Cell' },
];

const alphaMetrics = computed(() => hasDartsAlphaMetrics(props.metrics || []));

const hasAlphas = computed(() => alphaMetrics.value.length > 0);

const heatViewHint = computed(() => {
	if (heatView.value === 'cell') return '当前轮次离散化后的 cell 结构';
	if (heatView.value === 'op') return '各候选算子在全部边上的平均概率';
	return '每条边每轮概率最高的算子, 颜色稳定表示该边趋于收敛';
});

const cellEpochMin = computed(() => alphaMetrics.value[0]?.epoch || 1);
const cellEpochMax = computed(() => alphaMetrics.value[alphaMetrics.value.length - 1]?.epoch || 1);
const cellEpochMarks = computed(() => {
	const marks: Record<number, string> = {};
	alphaMetrics.value.forEach((m: any) => {
		marks[m.epoch] = String(m.epoch);
	});
	return marks;
});

const currentDiscrete = computed(() => {
	const m =
		alphaMetrics.value.find((x: any) => x.epoch === cellEpoch.value) ||
		alphaMetrics.value[alphaMetrics.value.length - 1];
	return m ? alphasToGenotype(m.extra.alphas) : null;
});

const opAverages = computed(() => {
	const ms = alphaMetrics.value;
	if (!ms.length) return { ops: [] as string[], epochs: [] as number[], series: [] as number[][] };
	const ops: string[] = ms[0].extra.alphas.ops || [];
	const epochs = ms.map((m: any) => m.epoch);
	const series = ops.map((_op: string, yi: number) =>
		ms.map((m: any) => {
			const matrix: number[][] = m.extra.alphas[heatCell.value] || [];
			if (!matrix.length) return 0;
			return matrix.reduce((s, row) => s + (row[yi] || 0), 0) / matrix.length;
		}),
	);
	return { ops, epochs, series };
});

const alphaBarelyMoved = computed(() => {
	const vals = opAverages.value.series.flat();
	if (vals.length < 2) return false;
	return Math.max(...vals) - Math.min(...vals) < 0.02;
});

const edgeLabels = (() => {
	const labels: string[] = [];
	for (let i = 0; i < 4; i++) for (let n = 0; n < 2 + i; n++) labels.push(`${n}→${i + 2}`);
	return labels;
})();

const OP_COLORS = ['#909399', '#f56c6c', '#e6a23c', '#67c23a', '#409eff', '#7c4dff', '#00bcd4', '#f06292'];

const ensureChart = () => {
	if (!heatChartRef.value) return null;
	if (heatChart) {
		const bound = heatChart.getDom?.();
		if (bound !== heatChartRef.value || heatChart.isDisposed()) {
			heatChart.dispose();
			heatChart = null;
		}
	}
	if (!heatChart) heatChart = echarts.init(heatChartRef.value);
	return heatChart;
};

const renderHeatmap = () => {
	if (!heatChartRef.value || !hasAlphas.value) return;
	const chart = ensureChart();
	if (!chart) return;
	const ms = alphaMetrics.value;
	const epochs = ms.map((m: any) => m.epoch);
	const ops: string[] = ms[0].extra.alphas.ops || [];
	if (heatView.value === 'op') {
		const { series } = opAverages.value;
		chart.setOption(
			{
				title: { text: `${heatCell.value} 细胞 · 算子平均权重`, textStyle: { fontSize: 14 } },
				tooltip: { trigger: 'axis', valueFormatter: (v: number) => `${(v * 100).toFixed(2)}%` },
				legend: { type: 'scroll', bottom: 0 },
				grid: { left: 56, right: 20, top: 46, bottom: 52 },
				xAxis: { type: 'category', name: 'epoch', data: epochs },
				yAxis: {
					type: 'value',
					name: '平均概率',
					min: 0,
					max: 0.4,
					axisLabel: { formatter: (v: number) => `${Math.round(v * 100)}%` },
				},
				series: ops.map((op, i) => ({
					name: op,
					type: 'line',
					smooth: true,
					symbol: 'circle',
					symbolSize: 8,
					data: (series[i] || []).map((v) => Number(v.toFixed(4))),
				})),
			},
			{ notMerge: true },
		);
		return;
	}
	const data: number[][] = [];
	ms.forEach((m: any, xi: number) => {
		const matrix: number[][] = m.extra.alphas[heatCell.value] || [];
		matrix.forEach((row, yi) => {
			data.push([xi, yi, row.indexOf(Math.max(...row))]);
		});
	});
	chart.setOption(
		{
			title: { text: `${heatCell.value} 细胞 · 各边胜出算子`, textStyle: { fontSize: 14 } },
			tooltip: {
				position: 'top',
				formatter: (p: any) => {
					const [xi, yi, v] = p.value;
					return `epoch ${epochs[xi]}<br/>边 ${edgeLabels[yi]} → ${ops[v]}`;
				},
			},
			grid: { left: 72, right: 20, top: 46, bottom: 96 },
			xAxis: { type: 'category', name: 'epoch', data: epochs, splitArea: { show: true } },
			yAxis: { type: 'category', name: '边', data: edgeLabels, inverse: true },
			visualMap: {
				type: 'piecewise',
				pieces: ops.map((op, i) => ({ value: i, label: op, color: OP_COLORS[i] })),
				orient: 'horizontal',
				left: 'center',
				bottom: 0,
			},
			series: [
				{
					type: 'heatmap',
					data,
					itemStyle: { borderColor: '#fff', borderWidth: 1 },
					emphasis: { itemStyle: { borderColor: '#303133', borderWidth: 1 } },
				},
			],
		},
		{ notMerge: true },
	);
};

watch([heatCell, heatView], async () => {
	await nextTick();
	if (heatView.value !== 'cell') renderHeatmap();
});

watch(alphaMetrics, (ms) => {
	if (!ms.length) return;
	const last = ms[ms.length - 1].epoch;
	if (!ms.some((m: any) => m.epoch === cellEpoch.value)) cellEpoch.value = last;
});

const dispose = () => {
	heatChart?.dispose();
	heatChart = null;
};

const resize = () => {
	heatChart?.resize();
};

const refresh = async () => {
	await nextTick();
	if (hasAlphas.value && heatView.value !== 'cell') renderHeatmap();
};

const getChartElement = () => heatChartRef.value;

defineExpose({ hasAlphas, dispose, resize, refresh, getChartElement });
</script>

<style scoped>
.arch-hint {
	margin: 0 0 10px;
	color: #606266;
	font-size: 13px;
	line-height: 1.6;
}
.arch-alert {
	margin-bottom: 12px;
}
.arch-toolbar {
	display: flex;
	gap: 12px;
	align-items: center;
	margin-bottom: 12px;
	flex-wrap: wrap;
}
.arch-toolbar-hint {
	color: #909399;
	font-size: 12px;
}
.cell-panel {
	border: 1px solid #ebeef5;
	border-radius: 8px;
	padding: 12px 16px 16px;
	background: #fafafa;
}
.cell-epoch-row {
	display: flex;
	align-items: center;
	margin-bottom: 8px;
}
.cell-grid {
	display: grid;
	grid-template-columns: 1fr 1fr;
	gap: 12px;
}
.cell-card {
	background: #fff;
	border: 1px solid #ebeef5;
	border-radius: 8px;
	padding: 10px 12px;
}
.cell-card h4 {
	margin: 0 0 8px;
	font-size: 14px;
}
.cell-card ul {
	margin: 0;
	padding: 0;
	list-style: none;
}
.cell-card li {
	display: flex;
	flex-wrap: wrap;
	align-items: center;
	gap: 6px;
	margin-bottom: 8px;
	font-size: 13px;
}
.node-idx {
	width: 52px;
	color: #909399;
}
.edge-chip {
	background: #ecf5ff;
	color: #409eff;
	border-radius: 4px;
	padding: 2px 8px;
	font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
	font-size: 12px;
}
.cell-text {
	margin: 12px 0 0;
	padding: 10px 12px;
	background: #fff;
	border: 1px dashed #dcdfe6;
	border-radius: 6px;
	font-size: 12px;
	line-height: 1.6;
	white-space: pre-wrap;
}
@media (max-width: 900px) {
	.cell-grid {
		grid-template-columns: 1fr;
	}
}
</style>
