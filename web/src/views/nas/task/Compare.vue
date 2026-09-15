<template>
	<el-drawer v-model="visible" title="多任务结果对比" size="90%" @close="cleanup">
		<!-- 任务选择区 -->
		<div class="compare-toolbar">
			<el-select
				v-model="selectedIds"
				multiple
				filterable
				collapse-tags
				collapse-tags-tooltip
				placeholder="选择要对比的任务(至少2个)"
				style="width: 560px"
			>
				<el-option v-for="t in taskOptions" :key="t.id" :label="optionLabel(t)" :value="t.id" />
			</el-select>
			<el-button type="primary" :loading="loading" :disabled="selectedIds.length < 2" @click="doCompare">开始对比</el-button>
			<span class="hint">搜索精度是超网验证集结果；对比结论请看重训测试集精度</span>
		</div>

		<template v-if="rows.length">
			<!-- 结果汇总表 -->
			<el-divider content-position="left">结果汇总</el-divider>
			<el-table :data="rows" border>
				<el-table-column prop="task_name" label="任务名称" min-width="150" show-overflow-tooltip />
				<el-table-column prop="algorithm_name" label="算法" width="110" align="center" />
				<el-table-column prop="dataset_name" label="数据集" width="110" align="center" />
				<el-table-column label="搜索准确率(%)" width="140" align="center">
					<template #default="{ row }">
						<span :class="{ 'best-val': isBest(row, 'best_acc') }">{{ row.result?.best_acc ?? '-' }}</span>
						<div class="col-hint">超网验证</div>
					</template>
				</el-table-column>
				<el-table-column label="重训准确率(%)" width="140" align="center">
					<template #default="{ row }">
						<template v-if="hasRetrain(row)">
							<span :class="{ 'best-val': isBest(row, 'eval_best_acc') }">{{ row.result.eval_best_acc }}</span>
							<div class="col-hint">测试集, 主结论</div>
						</template>
						<span v-else class="muted">未重训</span>
					</template>
				</el-table-column>
				<el-table-column label="参数量(M)" width="110" align="center">
					<template #default="{ row }">
						<span :class="{ 'best-val': isBest(row, 'params_m') }">{{ row.result?.params_m ?? '-' }}</span>
					</template>
				</el-table-column>
				<el-table-column label="计算量(MFLOPs)" width="130" align="center">
					<template #default="{ row }">
						<span :class="{ 'best-val': isBest(row, 'flops_m') }">{{ row.result?.flops_m ?? '-' }}</span>
					</template>
				</el-table-column>
				<el-table-column label="搜索最优轮次" width="120" align="center">
					<template #default="{ row }">{{ row.result?.best_epoch ?? '-' }}</template>
				</el-table-column>
				<el-table-column label="重训最优轮次" width="120" align="center">
					<template #default="{ row }">
						<template v-if="hasRetrain(row)">{{ row.result.eval_best_epoch ?? '-' }}</template>
						<span v-else class="muted">未重训</span>
					</template>
				</el-table-column>
			</el-table>

			<template v-if="paretoPoints.length >= 2">
				<el-divider content-position="left">Pareto 前沿 (绿色=非支配解, 主结论用重训 test acc)</el-divider>
				<p class="hint">横轴为 Params 或 FLOPs(越小越好), 纵轴为准确率(越大越好)。未重训任务使用搜索 val acc。</p>
				<div class="pareto-grid">
					<div ref="paretoParamsRef" class="pareto-chart" />
					<div ref="paretoFlopsRef" class="pareto-chart" />
				</div>
			</template>

			<!-- 曲线叠加对比: 按阶段过滤, 避免搜索/重训 epoch 叠在同一条轴上 -->
			<div class="chart-toolbar">
				<span class="hint">曲线阶段</span>
				<el-radio-group v-model="chartPhase" size="small" @change="onChartPhaseChange">
					<el-radio-button value="search">架构搜索</el-radio-button>
					<el-radio-button value="retrain">重训评估</el-radio-button>
				</el-radio-group>
			</div>
			<el-alert
				v-if="rspsSearchHint"
				type="info"
				:closable="false"
				show-icon
				class="rsps-hint"
				:title="rspsSearchHint"
			/>
			<el-divider content-position="left">{{ chartPhaseTitle }} · 验证准确率</el-divider>
			<div ref="accChartRef" style="height: 320px"></div>
			<el-divider content-position="left">{{ chartPhaseTitle }} · 验证损失</el-divider>
			<div ref="lossChartRef" style="height: 320px"></div>

			<template v-if="chartPhase === 'search' && sampleCompareRows.length">
				<el-divider content-position="left">采样架构对比 (RSPS 等)</el-divider>
				<p class="hint">各任务采样步验证精度; 点击柱子查看 genotype(详情页有更完整交互)。</p>
				<div class="sample-grid">
					<div v-for="row in sampleCompareRows" :key="row.id" class="sample-card">
						<div class="arch-title">{{ row.task_name }}</div>
						<div :ref="(el) => setSampleChartRef(row.id, el)" class="sample-chart" />
					</div>
				</div>
			</template>

			<!-- 架构图并排 -->
			<el-divider content-position="left">架构图对比</el-divider>
			<div class="arch-grid">
				<div v-for="row in rows" :key="row.id" class="arch-card">
					<div class="arch-title">{{ row.task_name }}</div>
					<el-image
						v-if="archUrl(row)"
						:src="archUrl(row)"
						:preview-src-list="[archUrl(row)]"
						fit="contain"
						style="width: 100%; height: 260px"
					/>
					<el-empty v-else description="暂无架构图" :image-size="40" />
				</div>
			</div>
		</template>
		<el-empty v-else-if="compared" description="所选任务暂无可对比的数据" :image-size="80" />
	</el-drawer>
</template>

<script lang="ts" setup>
import { computed, nextTick, onBeforeUnmount, ref } from 'vue';
import * as echarts from 'echarts';
import { ElMessage } from 'element-plus';
import { getBaseURL } from '/@/utils/baseUrl';
import { GetList, GetMetrics, GetResult } from './api';
import { getTaskCapabilities, hasFeature } from './capabilities';
import { computeParetoFrontier, toParetoScatterSeries } from './pareto';
import { extractSamplePoints } from './sampleMetrics';
import type { NasMetric, NasResult, NasTask } from './types';

const HIGHER_BETTER = new Set(['best_acc', 'eval_best_acc']);

type CompareRow = NasTask & {
	metrics: NasMetric[];
	result: NasResult | null;
};

const visible = ref(false);
const loading = ref(false);
const compared = ref(false);
const chartPhase = ref<'search' | 'retrain'>('search');
const taskOptions = ref<any[]>([]);
const selectedIds = ref<number[]>([]);
const rows = ref<CompareRow[]>([]);
const accChartRef = ref();
const lossChartRef = ref();
const paretoParamsRef = ref();
const paretoFlopsRef = ref();
const sampleChartRefs = new Map<number, HTMLElement>();
const sampleCharts = new Map<number, echarts.ECharts>();
let accChart: echarts.ECharts | null = null;
let lossChart: echarts.ECharts | null = null;
let paretoParamsChart: echarts.ECharts | null = null;
let paretoFlopsChart: echarts.ECharts | null = null;

const paretoPoints = computed(() =>
	rows.value
		.filter((r) => r.result && (r.result.eval_best_acc != null || r.result.best_acc != null))
		.map((r) => ({
			id: r.id,
			task_name: r.task_name,
			eval_best_acc: r.result?.eval_best_acc,
			best_acc: r.result?.best_acc,
			params_m: r.result?.params_m,
			flops_m: r.result?.flops_m,
		})),
);

const chartPhaseTitle = computed(() => (chartPhase.value === 'retrain' ? '重训评估(测试集)' : '架构搜索(超网验证)'));

const hasRspsSearchRows = computed(() =>
	rows.value.some((r) => hasFeature(getTaskCapabilities(r), 'sample_metrics', r.algorithm_code)),
);

const rspsSearchHint = computed(() => {
	if (chartPhase.value !== 'search' || !hasRspsSearchRows.value) return '';
	return 'RSPS 等采样搜索: 预热步含 train/val, 采样步仅 val; 横轴为搜索 step, 非严格 epoch。';
});

const sampleCompareRows = computed(() =>
	rows.value.filter(
		(r) =>
			hasFeature(getTaskCapabilities(r), 'sample_metrics', r.algorithm_code) &&
			extractSamplePoints(r.metrics, r.result).length > 0,
	),
);

const setSampleChartRef = (id: number, el: unknown) => {
	if (el instanceof HTMLElement) sampleChartRefs.set(id, el);
	else sampleChartRefs.delete(id);
};

// 下拉选项文案: 任务名(算法/数据集)
const optionLabel = (t: any) => `${t.task_name} (${t.algorithm_name}/${t.dataset_name})`;

// 架构图完整URL: 后端存media下相对路径, 前端拼API基地址
const archUrl = (row: any) => (row.result?.arch_image ? getBaseURL('media/' + row.result.arch_image) : '');

const hasRetrain = (row: any) => row.result?.eval_best_acc != null;

// 判断某行某指标是否为参与对比中的最优值; 准确率取最大, 参数量/FLOPs取最小; 未重训不参与重训列高亮
const isBest = (row: any, key: string) => {
	const vals = rows.value.map((r) => r.result?.[key]).filter((v) => v != null);
	if (!vals.length || row.result?.[key] == null) return false;
	const best = HIGHER_BETTER.has(key) ? Math.max(...vals) : Math.min(...vals);
	return row.result[key] === best;
};

const phaseMetrics = (row: CompareRow) =>
	(row.metrics || []).filter((m) => (m.phase || 'search') === chartPhase.value);

const metricPhaseLabel = (m: NasMetric) => {
	const phase = m.extra?.phase;
	if (phase === 'warmup') return '预热';
	if (phase === 'sample') return `采样#${m.extra?.sample_idx ?? ''}`;
	return '';
};

// 拉取单个任务的指标与结果, 组装成一行对比数据
const fetchOne = async (id: number): Promise<CompareRow> => {
	const taskInfo = taskOptions.value.find((t) => t.id === id) || {};
	const [metricRes, resultRes] = await Promise.all([GetMetrics(id), GetResult(id)]);
	return {
		...(taskInfo as NasTask),
		id,
		metrics: (metricRes.data || []) as NasMetric[],
		result: ((resultRes.data || [])[0] || null) as NasResult | null,
	};
};

const doCompare = async () => {
	if (selectedIds.value.length < 2) {
		ElMessage.warning('请至少选择2个任务');
		return;
	}
	loading.value = true;
	try {
		rows.value = await Promise.all([...selectedIds.value].map(fetchOne));
		compared.value = true;
		await nextTick();
		renderCharts();
		renderSampleCharts();
		renderParetoCharts();
	} catch (e) {
		ElMessage.error('加载对比数据失败');
	} finally {
		loading.value = false;
	}
};

const xAxisName = computed(() =>
	chartPhase.value === 'search' && hasRspsSearchRows.value ? 'step' : 'epoch',
);

// 叠加曲线: 每个任务一条线, x轴为 step/epoch 数值轴(兼容各任务轮次不同)
const renderCharts = () => {
	if (!accChartRef.value || !lossChartRef.value) return;
	if (!accChart) accChart = echarts.init(accChartRef.value);
	if (!lossChart) lossChart = echarts.init(lossChartRef.value);
	const names = rows.value.map((r) => r.task_name);
	const buildOption = (title: string, yName: string, pick: (m: NasMetric) => number | null | undefined) => ({
		title: { text: title, textStyle: { fontSize: 14 } },
		tooltip: {
			trigger: 'axis',
			formatter(params: any) {
				const p = Array.isArray(params) ? params[0] : params;
				const row = rows.value.find((r) => r.task_name === p.seriesName);
				const metric = phaseMetrics(row!).find((m) => m.epoch === p.value[0]);
				const tag = metric ? metricPhaseLabel(metric) : '';
				return `${p.seriesName}<br/>${xAxisName.value} ${p.value[0]}${tag ? ` (${tag})` : ''}<br/>${yName}: ${p.value[1] ?? '-'}`;
			},
		},
		legend: { data: names },
		grid: { left: 50, right: 20, top: 50, bottom: 30 },
		xAxis: { type: 'value', name: xAxisName.value, minInterval: 1 },
		yAxis: { type: 'value', name: yName },
		series: rows.value.map((r) => ({
			name: r.task_name,
			type: 'line',
			smooth: true,
			showSymbol: chartPhase.value === 'search' && hasRspsSearchRows.value,
			data: phaseMetrics(r).map((m) => [m.epoch, pick(m)]),
		})),
	});
	accChart.setOption(buildOption(chartPhaseTitle.value + ' · 验证准确率', 'acc(%)', (m) => m.val_acc), { notMerge: true });
	lossChart.setOption(buildOption(chartPhaseTitle.value + ' · 验证损失', 'loss', (m) => m.val_loss), { notMerge: true });
};

const onChartPhaseChange = async () => {
	await nextTick();
	renderCharts();
	renderSampleCharts();
};

const buildParetoOption = (title: string, xName: string, xKey: 'params_m' | 'flops_m', seriesData: any[]) => ({
	title: { text: title, textStyle: { fontSize: 14 } },
	tooltip: {
		trigger: 'item',
		formatter: (p: any) => `${p.data.name}<br/>${xName}: ${p.value[0]}<br/>acc: ${p.value[1]}%`,
	},
	grid: { left: 50, right: 20, top: 50, bottom: 40 },
	xAxis: { type: 'value', name: xName },
	yAxis: { type: 'value', name: 'acc(%)' },
	series: [{ type: 'scatter', data: seriesData }],
});

const renderParetoCharts = () => {
	if (paretoPoints.value.length < 2) return;
	const { paretoIds } = computeParetoFrontier(paretoPoints.value);
	if (paretoParamsRef.value) {
		if (!paretoParamsChart) paretoParamsChart = echarts.init(paretoParamsRef.value);
		const data = toParetoScatterSeries(paretoPoints.value, paretoIds, 'params_m');
		if (data.length) {
			paretoParamsChart.setOption(
				buildParetoOption('Acc vs Params (Pareto)', 'Params(M)', 'params_m', data),
				{ notMerge: true },
			);
		}
	}
	if (paretoFlopsRef.value) {
		if (!paretoFlopsChart) paretoFlopsChart = echarts.init(paretoFlopsRef.value);
		const data = toParetoScatterSeries(paretoPoints.value, paretoIds, 'flops_m');
		if (data.length) {
			paretoFlopsChart.setOption(
				buildParetoOption('Acc vs FLOPs (Pareto)', 'FLOPs(M)', 'flops_m', data),
				{ notMerge: true },
			);
		}
	}
};

const renderSampleCharts = () => {
	sampleCharts.forEach((c) => c.dispose());
	sampleCharts.clear();
	sampleCompareRows.value.forEach((row) => {
		const el = sampleChartRefs.get(row.id);
		if (!el) return;
		const points = extractSamplePoints(row.metrics, row.result);
		if (!points.length) return;
		const chart = echarts.init(el);
		sampleCharts.set(row.id, chart);
		chart.setOption({
			tooltip: { trigger: 'axis' },
			grid: { left: 40, right: 10, top: 20, bottom: 30 },
			xAxis: { type: 'category', data: points.map((p) => `#${p.sample}`) },
			yAxis: { type: 'value', name: 'val%' },
			series: [
				{
					type: 'bar',
					data: points.map((p) => ({
						value: p.val_acc,
						itemStyle: p.is_best ? { color: '#67c23a' } : undefined,
					})),
				},
			],
		});
	});
};

// 打开抽屉: 载入全部任务作选项, 可传入预选任务id
const open = async (presetIds?: number[]) => {
	visible.value = true;
	rows.value = [];
	compared.value = false;
	chartPhase.value = 'search';
	selectedIds.value = [];
	try {
		const res: any = await GetList({ limit: 999 } as any);
		taskOptions.value = res.data || [];
	} catch (e) {
		ElMessage.error('加载任务列表失败');
		return;
	}
	if (presetIds?.length) {
		selectedIds.value = presetIds.filter((id) => taskOptions.value.some((t) => t.id === id));
		if (selectedIds.value.length >= 2) await doCompare();
	}
};

const cleanup = () => {
	rows.value = [];
	compared.value = false;
};

onBeforeUnmount(() => {
	accChart?.dispose();
	lossChart?.dispose();
	paretoParamsChart?.dispose();
	paretoFlopsChart?.dispose();
	sampleCharts.forEach((c) => c.dispose());
	sampleCharts.clear();
});

defineExpose({ open });
</script>

<style scoped>
.compare-toolbar {
	display: flex;
	align-items: center;
	gap: 12px;
	margin-bottom: 8px;
}
.hint {
	color: #909399;
	font-size: 12px;
}
.col-hint {
	color: #909399;
	font-size: 11px;
	line-height: 1.2;
	margin-top: 2px;
}
.muted {
	color: #909399;
}
.best-val {
	color: #67c23a;
	font-weight: bold;
}
.chart-toolbar {
	display: flex;
	align-items: center;
	gap: 12px;
	margin: 8px 0 4px;
}
.arch-grid {
	display: flex;
	flex-wrap: wrap;
	gap: 16px;
}
.arch-card {
	flex: 1 1 320px;
	min-width: 280px;
	padding: 12px;
	border: 1px solid #ebeef5;
	border-radius: 6px;
}
.arch-title {
	margin-bottom: 8px;
	font-weight: bold;
	text-align: center;
}
.rsps-hint {
	margin: 8px 0;
}
.sample-grid {
	display: flex;
	flex-wrap: wrap;
	gap: 16px;
	margin-bottom: 8px;
}
.sample-card {
	flex: 1 1 320px;
	min-width: 280px;
	padding: 12px;
	border: 1px solid #ebeef5;
	border-radius: 6px;
}
.sample-chart {
	height: 220px;
}
.pareto-grid {
	display: flex;
	flex-wrap: wrap;
	gap: 16px;
	margin-bottom: 12px;
}
.pareto-chart {
	flex: 1 1 360px;
	height: 300px;
	min-width: 320px;
}
</style>
