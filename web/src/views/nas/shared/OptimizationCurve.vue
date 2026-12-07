<template>
	<div v-if="hasData" class="optimization-curve">
		<div class="optimization-curve__head">
			<div class="optimization-curve__title">{{ isZeroCost ? '搜索优化曲线(代理分数, 非精度)' : '搜索优化曲线' }}</div>
			<div v-if="bestAcc != null" class="optimization-curve__best">
				当前最优 <strong>{{ bestAcc }}{{ isZeroCost ? '' : '%' }}</strong>
				<span v-if="bestEpoch != null"> · {{ isZeroCost ? '步' : 'epoch' }} {{ bestEpoch }}</span>
			</div>
		</div>
		<div ref="chartRef" class="optimization-curve__chart" :style="{ height }" />
	</div>
</template>

<script lang="ts" setup>
import { ref, computed, watch, onBeforeUnmount, onMounted, nextTick } from 'vue';
import * as echarts from 'echarts';
import type { NasMetric } from '../task/types';
import { isZeroCostMetric } from '../task/sampleMetrics';

const props = withDefaults(
	defineProps<{
		metrics: NasMetric[];
		height?: string;
		phase?: string;
	}>(),
	{
		height: '220px',
		phase: 'search',
	},
);

const chartRef = ref<HTMLElement>();
let chart: echarts.ECharts | null = null;
let resizeObserver: ResizeObserver | null = null;

type SeriesData = {
	epochs: number[];
	valAcc: (number | null)[];
	bestSoFar: (number | null)[];
	bestEpoch: number | null;
	bestAcc: number | null;
};

const buildSeries = (metrics: NasMetric[]): SeriesData => {
	const rows = (metrics || [])
		.filter((m) => (m.phase || 'search') === props.phase && m.val_acc != null && m.val_acc !== '')
		.sort((a, b) => (a.epoch ?? 0) - (b.epoch ?? 0));

	let runningBest = -Infinity;
	let bestEpoch: number | null = null;
	const epochs: number[] = [];
	const valAcc: number[] = [];
	const bestSoFar: number[] = [];

	for (const row of rows) {
		const epoch = row.epoch ?? epochs.length + 1;
		const acc = Number(row.val_acc);
		epochs.push(epoch);
		valAcc.push(acc);
		if (acc > runningBest) {
			runningBest = acc;
			bestEpoch = epoch;
		}
		bestSoFar.push(runningBest);
	}

	return {
		epochs,
		valAcc,
		bestSoFar,
		bestEpoch,
		bestAcc: runningBest === -Infinity ? null : runningBest,
	};
};

const seriesData = computed(() => buildSeries(props.metrics));
const hasData = computed(() => seriesData.value.epochs.length > 0);
const bestAcc = computed(() => seriesData.value.bestAcc);
const bestEpoch = computed(() => seriesData.value.bestEpoch);
// 零成本代理的 val_acc 是代理分数(可达数千), 不能按百分比展示
const isZeroCost = computed(() => (props.metrics || []).some(isZeroCostMetric));
const valueSuffix = computed(() => (isZeroCost.value ? '' : '%'));
const metricName = computed(() => (isZeroCost.value ? '代理分数' : '验证准确率'));

const render = async () => {
	await nextTick();
	if (!chartRef.value || !hasData.value) return;
	if (!chart || chart.isDisposed()) {
		chart = echarts.init(chartRef.value);
	}
	const { epochs, valAcc, bestSoFar, bestEpoch: be, bestAcc: ba } = seriesData.value;
	const markPoint =
		be != null && ba != null
			? {
					data: [{ name: '当前最优', coord: [String(be), ba], value: `${ba}${valueSuffix.value}` }],
					symbol: 'pin',
					symbolSize: 42,
					label: { formatter: '{c}', fontSize: 11 },
				}
			: undefined;

	chart.setOption(
		{
			tooltip: {
				trigger: 'axis',
				formatter: (params: any) => {
					const items = Array.isArray(params) ? params : [params];
					const epoch = items[0]?.axisValue ?? '';
					const lines = [`轮次/步: ${epoch}`];
					for (const p of items) {
						if (p.value != null) lines.push(`${p.seriesName}: ${p.value}${valueSuffix.value}`);
					}
					return lines.join('<br/>');
				},
			},
			legend: { data: [metricName.value, '累计最优'], bottom: 0 },
			grid: { left: 60, right: 40, top: 40, bottom: 40, containLabel: true },
			xAxis: { type: 'category', name: isZeroCost.value ? '步' : '轮', nameLocation: 'end', nameGap: 15, data: epochs.map(String), boundaryGap: false },
			yAxis: { type: 'value', name: isZeroCost.value ? '代理分数' : '准确率(%)', nameLocation: 'end', nameGap: 15, scale: true },
			series: [
				{
					name: metricName.value,
					type: 'line',
					smooth: true,
					showSymbol: epochs.length <= 30,
					symbolSize: 4,
					lineStyle: { width: 1.5, opacity: 0.65 },
					itemStyle: { color: '#909399' },
					data: valAcc,
				},
				{
					name: '累计最优',
					type: 'line',
					smooth: false,
					step: 'end',
					showSymbol: false,
					lineStyle: { width: 2.5 },
					itemStyle: { color: '#409eff' },
					data: bestSoFar,
					markPoint,
					areaStyle: {
						color: {
							type: 'linear',
							x: 0,
							y: 0,
							x2: 0,
							y2: 1,
							colorStops: [
								{ offset: 0, color: 'rgba(64, 158, 255, 0.18)' },
								{ offset: 1, color: 'rgba(64, 158, 255, 0.02)' },
							],
						},
					},
				},
			],
		},
		{ notMerge: true },
	);
	chart.resize();
};

const setupResizeObserver = () => {
	resizeObserver?.disconnect();
	if (typeof ResizeObserver === 'undefined' || !chartRef.value) return;
	resizeObserver = new ResizeObserver(() => chart?.resize());
	resizeObserver.observe(chartRef.value);
};

watch(
	() => props.metrics,
	() => {
		if (hasData.value) render();
	},
	{ deep: true },
);

watch(hasData, (ok) => {
	if (ok) {
		render();
		setupResizeObserver();
	}
});

onMounted(() => {
	if (hasData.value) {
		render();
		setupResizeObserver();
	}
});

onBeforeUnmount(() => {
	resizeObserver?.disconnect();
	chart?.dispose();
	chart = null;
});

defineExpose({
	refresh: render,
	resize: () => chart?.resize(),
	dispose: () => {
		resizeObserver?.disconnect();
		chart?.dispose();
		chart = null;
	},
});
</script>

<style scoped lang="scss">
.optimization-curve {
	margin-bottom: 16px;
	padding: 14px 16px;
	border-radius: var(--nas-card-radius, 12px);
	border: 1px solid var(--el-border-color-lighter);
	background: var(--el-bg-color);

	&__head {
		display: flex;
		align-items: baseline;
		justify-content: space-between;
		gap: 12px;
		margin-bottom: 8px;
	}

	&__title {
		font-size: 14px;
		font-weight: 600;
		color: var(--el-text-color-primary);
	}

	&__best {
		font-size: 12px;
		color: var(--el-text-color-secondary);

		strong {
			color: var(--el-color-primary);
			font-size: 14px;
		}
	}

	&__chart {
		width: 100%;
	}
}
</style>
