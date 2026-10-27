<template>
	<template v-if="samplePoints.length">
		<el-divider content-position="left">采样架构评估</el-divider>
		<p class="sample-hint">
			预热后的每个采样步随机生成一个架构, 用超网共享权重在验证集上估计精度; 柱越高表示该候选架构越好。点击柱子查看该步 genotype。
		</p>
		<div ref="chartRef" style="height: 280px"></div>
		<el-card v-if="selectedPoint" shadow="never" class="genotype-card">
			<template #header>
				<div class="genotype-head">
					<span>采样 #{{ selectedPoint.sample }} · 验证准确率 {{ selectedPoint.val_acc }}%</span>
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
	type SampleMetricPoint,
} from './sampleMetrics';

const labelForPoint = (p: SampleMetricPoint) => {
	if (p.phase === 'cycle') return `进化 ${p.sample}`;
	if (p.phase === 'init') return `初始 ${p.sample}`;
	return `采样 ${p.sample}`;
};

const props = defineProps<{
	metrics: any[];
	result?: any;
	showSampleMetrics?: boolean;
}>();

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
	const labels = points.map((p) => labelForPoint(p));
	const values = points.map((p) => p.val_acc);
	const hasEvolution = points.some((p) => p.phase === 'cycle' || p.phase === 'init');
	const chartTitle = hasEvolution ? '各进化候选架构验证准确率' : '各随机架构验证准确率';
	const axisName = hasEvolution ? '候选' : '采样';

	chart.setOption(
		{
			title: { text: chartTitle, textStyle: { fontSize: 14 } },
			tooltip: {
				trigger: 'axis',
				formatter(params: any) {
					const p = Array.isArray(params) ? params[0] : params;
					const pt = points[p.dataIndex] as SampleMetricPoint;
					const tag = pt.is_best ? ' (最优)' : '';
					return `step ${pt.step}<br/>${labelForPoint(pt)}: ${pt.val_acc}%${tag}<br/>点击查看 genotype`;
				},
			},
			grid: { left: 50, right: 48, top: 50, bottom: 40, containLabel: true },
			xAxis: { type: 'category', name: axisName, nameLocation: 'end', nameGap: 8, data: labels },
			yAxis: { type: 'value', name: '验证准确率(%)' },
			series: [
				{
					name: '验证准确率',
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
