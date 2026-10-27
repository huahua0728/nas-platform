<template>
	<template v-if="points.length >= 2">
		<el-divider content-position="left">搜索 Pareto 前沿 (绿色=非支配解)</el-divider>
		<p class="hint">
			各控制器步采样的架构在验证集上的精度与参数量; 非支配判定对 100/acc 与参数量均取最小。灰色为被支配候选(勿按步序连线), 绿色为非支配解。
		</p>
		<div ref="chartRef" class="mo-pareto-chart" />
	</template>
</template>

<script lang="ts" setup>
import { ref, computed, watch, onBeforeUnmount, nextTick } from 'vue';
import * as echarts from 'echarts';
import { computeParetoFrontier, splitParetoScatterSeries } from './pareto';
import { extractMultiObjectiveSearchPoints } from './multiObjectiveSearchPoints';
import type { NasMetric } from './types';

const props = defineProps<{ metrics: NasMetric[] }>();

const chartRef = ref<HTMLElement>();
let chart: echarts.ECharts | null = null;

const points = computed(() => extractMultiObjectiveSearchPoints(props.metrics || []));

const render = async () => {
	await nextTick();
	if (!chartRef.value || points.value.length < 2) return;
	if (!chart) chart = echarts.init(chartRef.value);
	const { paretoKeys } = computeParetoFrontier(points.value, { objectives: ['acc', 'params'] });
	const layers = splitParetoScatterSeries(points.value, paretoKeys, 'params_m');
	const series: any[] = [];
	if (layers.dominated.length) {
		series.push({ name: '被支配候选', type: 'scatter', data: layers.dominated, z: 1 });
	}
	series.push({
		name: '非支配解',
		type: 'scatter',
		data: layers.frontier,
		itemStyle: { color: '#67c23a' },
		z: 2,
	});
	chart.setOption(
		{
			title: { text: '准确率 vs 参数量 (Pareto)', textStyle: { fontSize: 14 } },
			legend: layers.dominated.length ? { data: ['被支配候选', '非支配解'], bottom: 0 } : undefined,
			tooltip: {
				trigger: 'item',
				formatter: (p: any) =>
					`${p.data.name}<br/>参数量(M): ${p.value[0]}<br/>准确率: ${p.value[1]}%`,
			},
			grid: { left: 56, right: 72, top: 50, bottom: layers.dominated.length ? 56 : 40, containLabel: true },
			xAxis: { type: 'value', name: '参数量(M)', nameLocation: 'end', nameGap: 10 },
			yAxis: { type: 'value', name: '准确率(%)' },
			series,
		},
		{ notMerge: true },
	);
};

watch(
	() => props.metrics,
	() => render(),
	{ deep: true },
);

onBeforeUnmount(() => {
	chart?.dispose();
	chart = null;
});

defineExpose({ render });
</script>

<style scoped>
.mo-pareto-chart {
	height: 300px;
}
.hint {
	font-size: 12px;
	color: var(--el-text-color-secondary);
	margin: 0 0 8px;
}
</style>
