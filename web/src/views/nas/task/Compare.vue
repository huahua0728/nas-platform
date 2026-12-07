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
			<div ref="reportRef" class="compare-report">
				<div class="compare-report__head">
					<div>
						<div class="compare-report__title">对比报告</div>
						<div class="compare-report__meta">
							共 {{ rows.length }} 个任务 · {{ reportTime }}
						</div>
					</div>
					<el-space>
						<el-button size="small" @click="copySummary">复制摘要</el-button>
						<el-button size="small" @click="printReport">打印报告</el-button>
					</el-space>
				</div>
				<div v-if="conclusions.length" class="compare-report__conclusions">
					<div v-for="(line, idx) in conclusions" :key="idx" class="conclusion-line">
						<span class="conclusion-badge">{{ idx + 1 }}</span>
						<span>{{ line }}</span>
					</div>
				</div>
			</div>

			<!-- 结果汇总表 -->
			<el-divider content-position="left">结果汇总</el-divider>
			<el-table :data="rows" border>
				<el-table-column prop="task_name" label="任务名称" min-width="150" show-overflow-tooltip />
				<el-table-column prop="algorithm_name" label="算法" width="110" align="center" />
				<el-table-column prop="dataset_name" label="数据集" width="110" align="center" />
			<el-table-column label="搜索最优值" width="140" align="center">
				<template #default="{ row }">
					<span :class="bestClass(row, 'best_acc')">
						<span v-if="isBest(row, 'best_acc')" class="best-icon">★</span>
						{{ row.result?.best_acc ?? '-' }}
					</span>
					<div class="col-hint">{{ isZeroCostRow(row) ? '代理分数(非精度)' : '超网验证(%)' }}</div>
				</template>
			</el-table-column>
				<el-table-column label="重训准确率(%)" width="140" align="center">
					<template #default="{ row }">
						<template v-if="hasRetrain(row)">
							<span :class="bestClass(row, 'eval_best_acc')">
								<span v-if="isBest(row, 'eval_best_acc')" class="best-icon">★</span>
								{{ row.result.eval_best_acc }}
							</span>
							<div class="col-hint">测试集, 主结论</div>
						</template>
						<span v-else class="muted">未重训</span>
					</template>
				</el-table-column>
				<el-table-column label="参数量(M)" width="110" align="center">
					<template #default="{ row }">
						<span :class="bestClass(row, 'params_m')">
							<span v-if="isBest(row, 'params_m')" class="best-icon">★</span>
							{{ row.result?.params_m ?? '-' }}
						</span>
					</template>
				</el-table-column>
				<el-table-column label="计算量(MFLOPs)" width="130" align="center">
					<template #default="{ row }">
						<span :class="bestClass(row, 'flops_m')">
							<span v-if="isBest(row, 'flops_m')" class="best-icon">★</span>
							{{ row.result?.flops_m ?? '-' }}
						</span>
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

			<template v-if="paretoChartPoints.length >= 2">
				<el-divider content-position="left">Pareto 前沿 (绿色=非支配解, 主结论用重训测试准确率)</el-divider>
				<p class="hint">
					横轴为参数量或计算量(越小越好), 纵轴为准确率(越大越好)。非支配判定在内部将准确率转为 100/acc 后与参数量/FLOPs 一并最小化; 灰色为被支配的搜索候选(不连线), 绿色为非支配解; 未重训任务使用搜索验证准确率(零成本代理分数非精度, 未重训不参与)。
				</p>
				<div class="pareto-grid">
					<div ref="paretoParamsRef" class="pareto-chart" />
					<div ref="paretoFlopsRef" class="pareto-chart" />
				</div>
			</template>

			<template v-if="showParallelCoords">
				<el-divider content-position="left">超参数平行坐标</el-divider>
				<p class="hint">每条折线代表一个任务, 纵轴为参数或结果指标。可观察「大 epoch / 小模型 → 高精度」等组合规律。</p>
				<div ref="parallelChartRef" class="parallel-chart" />
			</template>

			<!-- 曲线叠加对比: 按阶段过滤, 避免搜索/重训 epoch 叠在同一条轴上 -->
			<div class="chart-toolbar">
				<span class="hint">曲线阶段</span>
				<el-radio-group v-model="chartPhase" size="small" @change="onChartPhaseChange">
					<el-radio-button value="search">架构搜索</el-radio-button>
					<el-radio-button value="retrain">重训评估</el-radio-button>
				</el-radio-group>
				<el-checkbox v-model="chartTopOnly" @change="onChartPhaseChange">仅显示 Top-3 曲线</el-checkbox>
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
			<div ref="accChartRef" class="curve-chart"></div>
			<el-divider content-position="left">{{ chartPhaseTitle }} · 验证损失</el-divider>
			<div ref="lossChartRef" class="curve-chart"></div>

		<template v-if="chartPhase === 'search' && sampleCompareRows.length">
			<el-divider content-position="left">采样架构对比 (RSPS / 零成本代理等)</el-divider>
			<p class="hint">各任务采样步验证精度(零成本代理任务为代理分数, 非精度); 点击柱子查看 genotype(详情页有更完整交互)。</p>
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
					<CellGraphView
						v-else-if="rowGenotype(row)"
						:genotype="rowGenotype(row)"
						:show-reduce="true"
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
import { buildCompareParetoCandidates } from './compareParetoPoints';
import { computeParetoFrontier, splitParetoScatterSeries } from './pareto';
import { extractSamplePoints, isZeroCostRow } from './sampleMetrics';
import { buildCompareConclusions, buildCompareSummaryText } from './compareReport';
import { buildParallelAxes, buildParallelSeries, hasParallelData } from './compareParallelCoords';
import CellGraphView from '../shared/CellGraphView.vue';
import type { NasMetric, NasResult, NasTask } from './types';

const HIGHER_BETTER = new Set(['best_acc', 'eval_best_acc']);

type CompareRow = NasTask & {
	metrics: NasMetric[];
	result: NasResult | null;
};

const emit = defineEmits<{ (e: 'closed'): void }>();

const visible = ref(false);
const loading = ref(false);
const compared = ref(false);
const chartPhase = ref<'search' | 'retrain'>('search');
const chartTopOnly = ref(false);
const reportRef = ref<HTMLElement>();
const reportTime = ref('');
const taskOptions = ref<any[]>([]);
const selectedIds = ref<number[]>([]);
const rows = ref<CompareRow[]>([]);
const accChartRef = ref();
const lossChartRef = ref();
const paretoParamsRef = ref();
const paretoFlopsRef = ref();
const parallelChartRef = ref();
const sampleChartRefs = new Map<number, HTMLElement>();
const sampleCharts = new Map<number, echarts.ECharts>();
let accChart: echarts.ECharts | null = null;
let lossChart: echarts.ECharts | null = null;
let paretoParamsChart: echarts.ECharts | null = null;
let paretoFlopsChart: echarts.ECharts | null = null;
let parallelChart: echarts.ECharts | null = null;

const PARALLEL_COLORS = ['#409eff', '#67c23a', '#e6a23c', '#f56c6c', '#7c4dff', '#00bcd4', '#909399', '#ff7043'];

const paretoChartPoints = computed(() => buildCompareParetoCandidates(rows.value));

const chartPhaseTitle = computed(() => (chartPhase.value === 'retrain' ? '重训评估(测试集)' : '架构搜索(超网验证)'));

const conclusions = computed(() => buildCompareConclusions(rows.value));
const showParallelCoords = computed(() => hasParallelData(rows.value));

const chartRows = computed(() => {
	// 搜索阶段零成本代理分数与精度不同量纲, 不叠加进准确率曲线(见下方采样架构对比)
	let pool = rows.value;
	if (chartPhase.value === 'search') pool = pool.filter((r) => !isZeroCostRow(r));
	if (!chartTopOnly.value || pool.length <= 3) return pool;
	const score = (r: CompareRow) => {
		if (chartPhase.value === 'retrain') return r.result?.eval_best_acc ?? -1;
		return r.result?.best_acc ?? -1;
	};
	return [...pool].sort((a, b) => score(b) - score(a)).slice(0, 3);
});

const hasRspsSearchRows = computed(() =>
	rows.value.some((r) => hasFeature(getTaskCapabilities(r), 'sample_metrics', r.algorithm_code)),
);

const hasZeroCostRows = computed(() => rows.value.some((r) => isZeroCostRow(r)));
const rspsSearchHint = computed(() => {
	if (chartPhase.value !== 'search') return '';
	const parts: string[] = [];
	if (hasRspsSearchRows.value) {
		parts.push('RSPS 等采样搜索: 预热步含训练/验证, 采样步仅验证; 横轴为搜索步数, 非严格轮次。');
	}
	if (hasZeroCostRows.value) {
		parts.push('零成本代理任务(SynFlow/NASWOT/SNIP/GraSP)搜索值为代理分数(非精度), 不参与准确率曲线叠加与最优高亮, 见下方采样架构对比; 重训后可参与精度对比。');
	}
	return parts.join(' ');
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
const rowGenotype = (row: CompareRow) => row.result?.genotype || null;

const hasRetrain = (row: any) => row.result?.eval_best_acc != null;

// 判断某行某指标是否为参与对比中的最优值; 准确率取最大, 参数量/FLOPs取最小; 未重训不参与重训列高亮
// 零成本代理分数与精度不同量纲, 不参与搜索最优值高亮
const isBest = (row: any, key: string) => {
	if (key === 'best_acc' && isZeroCostRow(row)) return false;
	const pool = key === 'best_acc' ? rows.value.filter((r) => !isZeroCostRow(r)) : rows.value;
	const vals = pool.map((r) => r.result?.[key]).filter((v) => v != null);
	if (!vals.length || row.result?.[key] == null) return false;
	const best = HIGHER_BETTER.has(key) ? Math.max(...vals) : Math.min(...vals);
	return row.result[key] === best;
};

const bestClass = (row: any, key: string) => (isBest(row, key) ? 'best-val' : '');

const copySummary = async () => {
	try {
		await navigator.clipboard.writeText(buildCompareSummaryText(rows.value));
		ElMessage.success('对比摘要已复制到剪贴板');
	} catch (e) {
		ElMessage.error('复制失败, 请手动选择文本');
	}
};

const printReport = () => {
	window.print();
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
		reportTime.value = new Date().toLocaleString();
		await nextTick();
		renderCharts();
		renderSampleCharts();
		renderParetoCharts();
		renderParallelChart();
	} catch (e) {
		ElMessage.error('加载对比数据失败');
	} finally {
		loading.value = false;
	}
};

const xAxisName = computed(() =>
	chartPhase.value === 'search' && hasRspsSearchRows.value ? '搜索步数' : '轮次',
);

const curveChartGrid = { left: 56, right: 72, top: 50, bottom: 40, containLabel: true };

// 叠加曲线: 每个任务一条线, x轴为搜索步数/轮次 数值轴(兼容各任务轮次不同)
const renderCharts = () => {
	if (!accChartRef.value || !lossChartRef.value) return;
	if (!accChart) accChart = echarts.init(accChartRef.value);
	if (!lossChart) lossChart = echarts.init(lossChartRef.value);
	const names = chartRows.value.map((r) => r.task_name);
	const buildOption = (title: string, yName: string, pick: (m: NasMetric) => number | null | undefined) => ({
		title: { text: title, textStyle: { fontSize: 14 } },
		tooltip: {
			trigger: 'axis',
			formatter(params: any) {
				const p = Array.isArray(params) ? params[0] : params;
				const row = chartRows.value.find((r) => r.task_name === p.seriesName);
				const metric = phaseMetrics(row!).find((m) => m.epoch === p.value[0]);
				const tag = metric ? metricPhaseLabel(metric) : '';
				return `${p.seriesName}<br/>${xAxisName.value} ${p.value[0]}${tag ? ` (${tag})` : ''}<br/>${yName}: ${p.value[1] ?? '-'}`;
			},
		},
		legend: { data: names },
		grid: curveChartGrid,
		xAxis: {
			type: 'value',
			name: xAxisName.value,
			minInterval: 1,
			nameLocation: 'end',
			nameGap: 10,
		},
		yAxis: { type: 'value', name: yName },
		series: chartRows.value.map((r) => ({
			name: r.task_name,
			type: 'line',
			smooth: true,
			showSymbol: chartPhase.value === 'search' && hasRspsSearchRows.value,
			data: phaseMetrics(r).map((m) => [m.epoch, pick(m)]),
		})),
	});
	accChart.setOption(buildOption(chartPhaseTitle.value + ' · 验证准确率', '准确率(%)', (m) => m.val_acc), { notMerge: true });
	lossChart.setOption(buildOption(chartPhaseTitle.value + ' · 验证损失', '损失', (m) => m.val_loss), { notMerge: true });
};

const onChartPhaseChange = async () => {
	await nextTick();
	renderCharts();
	renderSampleCharts();
};

const buildParetoOption = (
	title: string,
	xName: string,
	layers: { dominated: any[]; frontier: any[] },
) => {
	const series: any[] = [];
	if (layers.dominated.length) {
		series.push({
			name: '被支配候选',
			type: 'scatter',
			data: layers.dominated,
			z: 1,
		});
	}
	series.push({
		name: '非支配解',
		type: 'scatter',
		data: layers.frontier,
		itemStyle: { color: '#67c23a' },
		z: 2,
	});
	return {
		title: { text: title, textStyle: { fontSize: 14 } },
		legend: layers.dominated.length ? { data: ['被支配候选', '非支配解'], bottom: 0 } : undefined,
		tooltip: {
			trigger: 'item',
			formatter: (p: any) => `${p.data.name}<br/>${xName}: ${p.value[0]}<br/>准确率: ${p.value[1]}%`,
		},
		grid: { left: 56, right: 72, top: 50, bottom: layers.dominated.length ? 56 : 40, containLabel: true },
		xAxis: { type: 'value', name: xName, nameLocation: 'end', nameGap: 10 },
		yAxis: { type: 'value', name: '准确率(%)' },
		series,
	};
};

const renderParallelChart = () => {
	if (!parallelChartRef.value || !showParallelCoords.value) return;
	const axes = buildParallelAxes(rows.value);
	if (axes.length < 3) return;
	if (!parallelChart) parallelChart = echarts.init(parallelChartRef.value);
	const seriesRows = buildParallelSeries(rows.value, axes);
	parallelChart.setOption(
		{
			parallelAxis: axes.map((axis, dim) => ({
				dim,
				name: axis.label,
				nameLocation: 'end',
				nameGap: 14,
				inverse: !!axis.inverse,
			})),
			parallel: {
				left: 60,
				right: 60,
				top: 36,
				bottom: 50,
				parallelAxisDefault: {
					type: 'value',
					nameTextStyle: { fontSize: 12 },
					axisLine: { lineStyle: { color: '#c0c4cc' } },
					axisLabel: { fontSize: 11 },
				},
			},
			tooltip: {
				trigger: 'item',
				formatter: (p: any) => {
					const lines = [p.name as string];
					axes.forEach((axis, idx) => {
						const val = p.value?.[idx];
						lines.push(`${axis.label}: ${val ?? '-'}`);
					});
					return lines.join('<br/>');
				},
			},
			series: [
				{
					type: 'parallel',
					lineStyle: { width: 2, opacity: 0.78 },
					smooth: true,
					data: seriesRows.map((row, idx) => ({
						name: row.name,
						value: row.values.map((v) => (v == null ? '-' : v)),
						lineStyle: { color: PARALLEL_COLORS[idx % PARALLEL_COLORS.length] },
					})),
				},
			],
		},
		{ notMerge: true },
	);
};

const renderParetoCharts = () => {
	const points = paretoChartPoints.value;
	if (points.length < 2) return;
	if (paretoParamsRef.value) {
		const { paretoKeys } = computeParetoFrontier(points, {
			objectives: ['acc', 'params'],
		});
		if (!paretoParamsChart) paretoParamsChart = echarts.init(paretoParamsRef.value);
		const layers = splitParetoScatterSeries(points, paretoKeys, 'params_m');
		if (layers.frontier.length || layers.dominated.length) {
			paretoParamsChart.setOption(
				buildParetoOption('准确率 vs 参数量 (Pareto)', '参数量(M)', layers),
				{ notMerge: true },
			);
		}
	}
	if (paretoFlopsRef.value) {
		const { paretoKeys } = computeParetoFrontier(points, {
			objectives: ['acc', 'flops'],
		});
		if (!paretoFlopsChart) paretoFlopsChart = echarts.init(paretoFlopsRef.value);
		const layers = splitParetoScatterSeries(points, paretoKeys, 'flops_m');
		if (layers.frontier.length || layers.dominated.length) {
			paretoFlopsChart.setOption(
				buildParetoOption('准确率 vs 计算量 (Pareto)', '计算量(MFLOPs)', layers),
				{ notMerge: true },
			);
		}
	}
};

const sampleChartGrid = { left: 56, right: 70, top: 44, bottom: 48, containLabel: true };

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
		const labelInterval = points.length > 20 ? Math.max(0, Math.ceil(points.length / 16) - 1) : 0;
		const zeroCost = isZeroCostRow(row);
		chart.setOption({
			tooltip: { trigger: 'axis' },
			grid: sampleChartGrid,
			xAxis: {
				type: 'category',
				data: points.map((p) => `#${p.sample}`),
				name: '采样序号',
				nameLocation: 'end',
				nameGap: 12,
				axisLabel: { interval: labelInterval },
			},
			yAxis: {
				type: 'value',
				name: zeroCost ? '代理分数' : '验证准确率(%)',
				nameLocation: 'end',
				nameGap: 12,
			},
			series: [
				{
					type: 'bar',
					barMaxWidth: 48,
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
	emit('closed');
};

onBeforeUnmount(() => {
	accChart?.dispose();
	lossChart?.dispose();
	paretoParamsChart?.dispose();
	paretoFlopsChart?.dispose();
	parallelChart?.dispose();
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
	height: 280px;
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
.parallel-chart {
	height: 360px;
	margin-bottom: 12px;
}
.curve-chart {
	height: 340px;
}
.compare-report {
	margin-bottom: 16px;
	padding: 16px 18px;
	border-radius: 12px;
	border: 1px solid var(--el-border-color-lighter);
	background: linear-gradient(135deg, var(--el-color-primary-light-9), var(--el-bg-color));
}
.compare-report__head {
	display: flex;
	align-items: flex-start;
	justify-content: space-between;
	gap: 12px;
	margin-bottom: 12px;
}
.compare-report__title {
	font-size: 18px;
	font-weight: 700;
	color: var(--el-text-color-primary);
}
.compare-report__meta {
	font-size: 12px;
	color: var(--el-text-color-secondary);
	margin-top: 4px;
}
.compare-report__conclusions {
	display: flex;
	flex-direction: column;
	gap: 8px;
}
.conclusion-line {
	display: flex;
	align-items: flex-start;
	gap: 8px;
	font-size: 13px;
	line-height: 1.5;
	color: var(--el-text-color-regular);
}
.conclusion-badge {
	flex: 0 0 20px;
	height: 20px;
	border-radius: 50%;
	background: var(--el-color-primary);
	color: #fff;
	font-size: 11px;
	display: inline-flex;
	align-items: center;
	justify-content: center;
	font-weight: 700;
}
.best-icon {
	color: #e6a23c;
	margin-right: 2px;
}
@media print {
	.compare-toolbar {
		display: none;
	}
}
</style>
