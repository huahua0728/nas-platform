<template>
	<template v-if="samplePoints.length">
		<el-divider content-position="left">{{ sectionTitle }}</el-divider>
		<p class="sample-hint">{{ sectionHint }}</p>
		<div ref="chartRef" style="height: 280px"></div>
		<el-card v-if="selectedPoint" shadow="never" class="genotype-card">
			<template #header>
				<div class="genotype-head">
					<span>{{ selectedPointLabel }} · {{ metricLabel }} {{ selectedPoint.val_acc }}{{ valueSuffix }}</span>
					<el-tag v-if="selectedPoint.is_best" type="success" size="small">当前最优</el-tag>
				</div>
			</template>
			<pre v-if="selectedGenotypeText" class="genotype-text">{{ selectedGenotypeText }}</pre>
			<span v-else class="no-genotype">该步未记录 genotype(旧任务或演示数据)</span>
		</el-card>
	</template>
</template>

<script lang="ts" setup>
import { ref, computed, watch, nextTick } from 'vue';
import * as echarts from 'echarts';
import {
	extractSamplePoints,
	formatGenotypeText,
	labelSamplePoint,
	resolveSampleSearchVizMode,
	sampleMetricsHint,
	sampleMetricsSectionTitle,
	type SampleMetricPoint,
	type SampleSearchVizMode,
} from './sampleMetrics';
import type { AlgorithmCapabilities } from './capabilities';

const props = defineProps<{
	metrics: any[];
	result?: any;
	showSampleMetrics?: boolean;
	vizMode?: SampleSearchVizMode;
	algorithmCapabilities?: AlgorithmCapabilities | null;
	algorithmCode?: string;
}>();

const effectiveVizMode = computed(
	() =>
		props.vizMode ??
		resolveSampleSearchVizMode(props.algorithmCapabilities, props.algorithmCode),
);

const sectionTitle = computed(() => sampleMetricsSectionTitle(effectiveVizMode.value));
const sectionHint = computed(() => sampleMetricsHint(effectiveVizMode.value));

// 零成本代理展示的是代理分数而非精度, 不带百分号
const isZeroCost = computed(() => effectiveVizMode.value === 'zero_cost');
const metricLabel = computed(() => (isZeroCost.value ? '代理分数' : '验证准确率'));
const valueSuffix = computed(() => (isZeroCost.value ? '' : '%'));

const chartMeta = computed(() => {
	const mode = effectiveVizMode.value;
	if (mode === 'zero_cost') {
		return { title: '各候选架构零成本代理分数', axis: '候选' };
	}
	if (mode === 'rl_controller') {
		return { title: '各控制器步子架构验证准确率', axis: '控制器步' };
	}
	if (mode === 'rl_episode') {
		return { title: '各 Episode 子架构验证准确率', axis: 'Episode' };
	}
	if (mode === 'evolution') {
		return { title: '各进化候选架构验证准确率', axis: '候选' };
	}
	return { title: '各随机架构验证准确率', axis: '采样' };
});

const chartRef = ref<HTMLElement>();
const selectedIndex = ref<number | null>(null);
let chart: echarts.ECharts | null = null;

const samplePoints = computed(() => {
	if (props.showSampleMetrics === false) return [];
	return extractSamplePoints(props.metrics || [], props.result);
});

const selectedPoint = computed(() => {
	if (selectedIndex.value == null || selectedIndex.value < 0) return null;
	return samplePoints.value[selectedIndex.value] || null;
});

const selectedGenotypeText = computed(() => formatGenotypeText(selectedPoint.value?.genotype));

const selectedPointLabel = computed(() => {
	const p = selectedPoint.value;
	return p ? labelSamplePoint(p) : '';
});

const pickDefaultIndex = (points: SampleMetricPoint[]) => {
	if (!points.length) return null;
	const bestIdx = points.findIndex((p) => p.is_best);
	return bestIdx >= 0 ? bestIdx : points.length - 1;
};

const renderChart = () => {
	if (!chartRef.value || !samplePoints.value.length) return;
	if (!chart || chart.isDisposed()) {
		chart = echarts.init(chartRef.value);
		chart.off('click');
		chart.on('click', (params: any) => {
			if (params?.dataIndex != null) selectedIndex.value = params.dataIndex;
		});
	}
	const points = samplePoints.value;
	const labels = points.map((p) => labelSamplePoint(p));
	const values = points.map((p) => p.val_acc);
	const { title: chartTitle, axis: axisName } = chartMeta.value;

	chart.setOption(
		{
			title: { text: chartTitle, textStyle: { fontSize: 14 } },
			tooltip: {
				trigger: 'axis',
				formatter(params: any) {
					const p = Array.isArray(params) ? params[0] : params;
					const pt = points[p.dataIndex] as SampleMetricPoint;
					const tag = pt.is_best ? ' (最优)' : '';
					return `step ${pt.step}<br/>${labelSamplePoint(pt)}: ${pt.val_acc}${valueSuffix.value}${tag}<br/>点击查看 genotype`;
				},
			},
			grid: { left: 70, right: 80, top: 60, bottom: 40, containLabel: true },
			xAxis: { type: 'category', name: axisName, nameLocation: 'end', nameGap: 20, data: labels },
			yAxis: { type: 'value', name: isZeroCost.value ? '代理分数' : '验证准确率(%)', nameLocation: 'end', nameGap: 25, nameTextStyle: { padding: [0, 0, 0, -40] } },
			series: [
				{
					name: metricLabel.value,
					type: 'bar',
					data: values.map((v, i) => ({
						value: v,
						itemStyle: {
							color:
								i === selectedIndex.value
									? '#e6a23c'
									: points[i].is_best
										? '#67c23a'
										: '#409eff',
						},
					})),
					barMaxWidth: 48,
					// 采样点多时不显示柱顶百分比, 避免标签重叠; 精确值见 tooltip / 下方 genotype 卡片
					label: { show: false },
				},
			],
		},
		{ notMerge: true },
	);
};

const dispose = () => {
	chart?.off('click');
	chart?.dispose();
	chart = null;
};

const resize = () => {
	chart?.resize();
};

const refresh = async () => {
	await nextTick();
	if (!samplePoints.value.length) {
		selectedIndex.value = null;
		return;
	}
	if (selectedIndex.value == null || selectedIndex.value >= samplePoints.value.length) {
		selectedIndex.value = pickDefaultIndex(samplePoints.value);
	}
	renderChart();
};

const getChartElement = () => chartRef.value;

watch(samplePoints, () => refresh(), { deep: true });
watch(selectedIndex, () => renderChart());

defineExpose({ samplePoints, dispose, resize, refresh, getChartElement });
</script>

<style scoped>
.sample-hint {
	color: #909399;
	font-size: 12px;
	margin: 0 0 12px;
	line-height: 1.5;
}
.genotype-card {
	margin-top: 12px;
}
.genotype-head {
	display: flex;
	align-items: center;
	justify-content: space-between;
	gap: 8px;
}
.genotype-text {
	margin: 0;
	font-family: monospace;
	font-size: 12px;
	white-space: pre-wrap;
	word-break: break-all;
}
.no-genotype {
	color: #909399;
	font-size: 12px;
}
</style>
