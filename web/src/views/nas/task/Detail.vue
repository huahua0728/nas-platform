<template>
	<el-drawer v-model="visible" class="task-detail-drawer" size="62%" @open="onDrawerOpen" @opened="onDrawerOpened" @close="onClose">
		<template #header>
			<div class="drawer-head">
				<span>任务详情</span>
				<div class="drawer-actions">
					<el-button
						v-if="canRetrain && showRetrainPresets"
						type="success"
						size="small"
						:loading="retraining"
						@click="retrainSamePreset"
					>
						按{{ searchPresetLabel }}重训
					</el-button>
					<el-button type="primary" size="small" :loading="exporting" :disabled="!canExport" @click="exportBundle">
						导出结果包
					</el-button>
				</div>
			</div>
		</template>
		<template v-if="task">
			<div class="detail-body">
				<el-tabs v-model="activeTab" class="detail-tabs" @tab-change="onTabChange">
					<el-tab-pane label="概览" name="overview">
						<TaskPhaseProgress :task="task" />

						<OptimizationCurve ref="optimizationCurveRef" :metrics="metrics" />

						<el-descriptions :column="2" border>
							<el-descriptions-item label="任务名称">{{ task.task_name }}</el-descriptions-item>
							<el-descriptions-item label="状态">
								<el-tag :type="statusTagType(task.status)">{{ task.status_label || task.status }}</el-tag>
								<span v-if="isActive" class="live-hint">实时更新中…</span>
							</el-descriptions-item>
							<el-descriptions-item label="算法">{{ task.algorithm_name }}</el-descriptions-item>
							<el-descriptions-item label="数据集">{{ task.dataset_name }}</el-descriptions-item>
							<el-descriptions-item label="创建时间">{{ task.create_datetime }}</el-descriptions-item>
							<el-descriptions-item v-if="task.started_time" label="开始时间">{{ task.started_time }}</el-descriptions-item>
							<el-descriptions-item label="任务参数" :span="2">
								<el-tag v-for="item in paramDisplayList" :key="item.key" style="margin-right: 6px; margin-bottom: 4px">
									{{ item.label }}: {{ item.display }}
								</el-tag>
							</el-descriptions-item>
							<el-descriptions-item v-if="task.error_msg || task.error_msg_display" label="错误信息" :span="2">
								<span style="color: #f56c6c; white-space: pre-wrap">{{ task.error_msg_display || task.error_msg }}</span>
								<pre v-if="task.error_log_tail" class="error-log-tail">{{ task.error_log_tail }}</pre>
							</el-descriptions-item>
						</el-descriptions>
						<div v-if="result" class="overview-kpi">
							<div class="kpi-item">
								<div class="kpi-label">{{ isZeroCostSearch ? '搜索最优代理分数' : '搜索最优 acc' }}</div>
								<div class="kpi-value">{{ result.best_acc ?? '-' }}{{ isZeroCostSearch ? '' : '%' }}</div>
							</div>
							<div class="kpi-item">
								<div class="kpi-label">重训测试 acc</div>
								<div class="kpi-value">{{ result.eval_best_acc != null ? `${result.eval_best_acc}%` : '未重训' }}</div>
							</div>
							<div class="kpi-item">
								<div class="kpi-label">参数量(M)</div>
								<div class="kpi-value">{{ result.params_m ?? '-' }}</div>
							</div>
							<div class="kpi-item">
								<div class="kpi-label">计算量(MFLOPs)</div>
								<div class="kpi-value">{{ result.flops_m ?? '-' }}</div>
							</div>
						</div>

						<el-collapse v-model="logExpanded" class="detail-log-collapse">
							<el-collapse-item name="logs">
								<template #title>
									<span class="detail-log-collapse__title">训练日志</span>
									<el-tag v-if="isActive" size="small" type="success" effect="plain" style="margin-left: 8px">
										实时
									</el-tag>
									<el-tag v-else-if="task.status === 'failed'" size="small" type="danger" effect="plain" style="margin-left: 8px">
										含错误
									</el-tag>
								</template>
								<TaskLogPanel v-if="activeTab === 'overview'" :task="task" height="320px" />
							</el-collapse-item>
						</el-collapse>
					</el-tab-pane>

					<el-tab-pane label="训练曲线" name="charts">
						<el-radio-group v-if="phases.length > 1" v-model="activePhase" size="small" class="phase-switch">
							<el-radio-button v-for="p in phases" :key="p" :value="p">{{ phaseLabel(p) }}</el-radio-button>
						</el-radio-group>
						<el-alert
							v-if="sampleSearchChartHint"
							type="info"
							:closable="false"
							show-icon
							class="chart-hint"
							:title="sampleSearchChartHint"
						/>
						<el-empty v-show="!phaseMetrics.length" description="暂无训练指标" :image-size="60" />
						<div v-show="phaseMetrics.length" class="chart-panel">
							<div v-show="!isZeroCostSearchPhase" ref="lossChartRef" style="height: 260px"></div>
							<div ref="accChartRef" style="height: 260px"></div>
						</div>
					</el-tab-pane>

					<el-tab-pane label="架构分析" name="arch">
						<el-alert
							v-if="showSampleMetrics && !showArchEvolution && archAnalysisAlert"
							type="info"
							:closable="false"
							show-icon
							class="chart-hint"
							:title="archAnalysisAlert.title"
							:description="archAnalysisAlert.description"
						/>
						<DartsArchEvolution v-if="showArchEvolution" ref="archEvolutionRef" :metrics="metrics" />
						<MultiObjectiveParetoChart
							v-if="showMultiObjectivePareto"
							ref="multiObjectiveParetoRef"
							:metrics="metrics"
						/>
						<SampleMetricsChart
							ref="sampleMetricsRef"
							:metrics="metrics"
							:result="result"
							:show-sample-metrics="showSampleMetrics"
							:viz-mode="sampleSearchVizMode"
						/>
						<BaselineCompare ref="baselineCompareRef" :task-id="task?.id" />
						<el-empty
							v-if="!showArchEvolution && !showSampleMetrics"
							description="当前算法暂无架构演化可视化"
							:image-size="60"
						/>
					</el-tab-pane>

					<el-tab-pane label="结果与导出" name="results">
						<el-alert
							v-if="canRetrain && result && result.eval_best_acc == null"
							type="success"
							:closable="false"
							show-icon
							class="arch-alert"
							:title="`搜索已完成。对比请看重训测试集精度, 可点右上角「按${searchPresetLabel}重训」。`"
						/>
						<el-empty v-if="!result" description="暂无结果(任务完成后生成)" :image-size="60" />
						<el-descriptions v-else :column="2" border>
							<el-descriptions-item :label="isZeroCostSearch ? '搜索最优代理分数' : '搜索最优准确率'">
								{{ result.best_acc }}{{ isZeroCostSearch ? '' : '%' }}
								<span v-if="isZeroCostSearch" class="stat-hint">代理分数非精度, 最终性能以重训为准</span>
							</el-descriptions-item>
							<el-descriptions-item :label="isZeroCostSearch ? '搜索最优步次' : '搜索最优轮次'">{{ result.best_epoch }}</el-descriptions-item>
							<el-descriptions-item label="重训最优准确率">
								<template v-if="result.eval_best_acc != null">{{ result.eval_best_acc }}%</template>
								<span v-else style="color: #909399">未重训</span>
							</el-descriptions-item>
							<el-descriptions-item label="重训最优轮次">{{ result.eval_best_epoch ?? '-' }}</el-descriptions-item>
							<el-descriptions-item label="参数量(M)">
								{{ result.params_m ?? '-' }}
								<span class="stat-hint">{{ result.eval_best_acc != null ? '重训评估网络' : '派生架构(搜索配置)' }}</span>
							</el-descriptions-item>
							<el-descriptions-item label="计算量(MFLOPs)">
								{{ result.flops_m ?? '-' }}
								<span class="stat-hint">不含辅助头, 一次前向</span>
							</el-descriptions-item>
							<el-descriptions-item v-if="result.genotype || result.genotype_text" label="架构结构" :span="2">
								<CellGraphView v-if="result.genotype" :genotype="result.genotype" />
								<div v-if="result.genotype_text" class="genotype-text">{{ result.genotype_text }}</div>
							</el-descriptions-item>
							<el-descriptions-item v-else-if="result.result_summary" label="结果摘要" :span="2">
								<div class="genotype-text">{{ result.result_summary }}</div>
							</el-descriptions-item>
							<el-descriptions-item v-if="showArchViz" label="架构图" :span="2">
								<el-image
									v-if="archImageUrl"
									:src="archImageUrl"
									:preview-src-list="[archImageUrl]"
									fit="contain"
									style="max-width: 100%; max-height: 420px"
								/>
								<el-button v-else size="small" type="primary" @click="renderArch">生成架构图</el-button>
							</el-descriptions-item>
							<el-descriptions-item v-if="modelUrl || onnxUrl" label="重训模型" :span="2">
								<el-link v-if="modelUrl" type="primary" :href="modelUrl" target="_blank" :underline="false" style="margin-right: 12px">
									下载权重(.pth)
								</el-link>
								<el-link v-if="onnxUrl" type="success" :href="onnxUrl" target="_blank" :underline="false">
									下载 ONNX
								</el-link>
							</el-descriptions-item>
						</el-descriptions>
					</el-tab-pane>

					<el-tab-pane label="训练日志" name="logs">
						<TaskLogPanel v-if="activeTab === 'logs'" :task="task" height="calc(100vh - 220px)" />
					</el-tab-pane>
				</el-tabs>
			</div>
		</template>
	</el-drawer>
</template>

<script lang="ts" setup>
import { ref, computed, watch, nextTick, onBeforeUnmount } from 'vue';
import * as echarts from 'echarts';
import { getBaseURL } from '/@/utils/baseUrl';
import { GetAll as GetAlgorithms } from '../algorithm/api';
import { GetObj, GetMetrics, GetResult, RenderArch, ExportTask, RetrainTask } from './api';
import { ElMessage, ElMessageBox } from 'element-plus';
import DartsArchEvolution from './DartsArchEvolution.vue';
import SampleMetricsChart from './SampleMetricsChart.vue';
import MultiObjectiveParetoChart from './MultiObjectiveParetoChart.vue';
import { hasMultiObjectiveSearchPoints } from './multiObjectiveSearchPoints';
import BaselineCompare from './BaselineCompare.vue';
import TaskLogPanel from './TaskLogPanel.vue';
import TaskPhaseProgress from '../shared/TaskPhaseProgress.vue';
import OptimizationCurve from '../shared/OptimizationCurve.vue';
import CellGraphView from '../shared/CellGraphView.vue';
import { hasDartsAlphaMetrics } from './arch';
import { getTaskCapabilities, hasFeature, hasPresets, taskSupportsRetrain } from './capabilities';
import { ensureTaskNotifyPermission, notifyTaskFinishedIfNeeded } from '../shared/taskNotify';
import { metricHasProbeValAcc, getArchAnalysisAlert, resolveSampleSearchVizMode, isZeroCostResult } from './sampleMetrics';
import { buildParamDisplayList } from './paramDisplay';
import { getPresetLabels, inferSearchPreset, retrainParamsFromSearch } from './presets';
import type { NasMetric, NasResult, NasTask } from './types';

const DETAIL_TABS = new Set(['overview', 'charts', 'arch', 'results', 'logs']);

const emit = defineEmits<{ (e: 'refresh', taskId?: number): void; (e: 'closed'): void }>();
const visible = ref(false);
const activeTab = ref('overview');
const task = ref<NasTask | null>(null);
const metrics = ref<NasMetric[]>([]);
const result = ref<NasResult | null>(null);
const lossChartRef = ref<HTMLElement>();
const accChartRef = ref<HTMLElement>();
const archEvolutionRef = ref<InstanceType<typeof DartsArchEvolution> | null>(null);
const sampleMetricsRef = ref<InstanceType<typeof SampleMetricsChart> | null>(null);
const multiObjectiveParetoRef = ref<InstanceType<typeof MultiObjectiveParetoChart> | null>(null);
const baselineCompareRef = ref<InstanceType<typeof BaselineCompare> | null>(null);
const optimizationCurveRef = ref<InstanceType<typeof OptimizationCurve> | null>(null);
const logExpanded = ref<string[]>([]);
let lossChart: echarts.ECharts | null = null;
let accChart: echarts.ECharts | null = null;
let timer: ReturnType<typeof setInterval> | null = null;
let resizeObserver: ResizeObserver | null = null;
let pollPreviousStatus: string | null = null;

const ensureChart = (el: HTMLElement | undefined, chart: echarts.ECharts | null) => {
	if (!el) return chart;
	if (chart) {
		const bound = chart.getDom?.();
		if (bound !== el || chart.isDisposed()) {
			chart.dispose();
			chart = null;
		}
	}
	if (!chart) chart = echarts.init(el);
	return chart;
};

const disposeCharts = () => {
	lossChart?.dispose();
	accChart?.dispose();
	archEvolutionRef.value?.dispose();
	sampleMetricsRef.value?.dispose();
	optimizationCurveRef.value?.dispose();
	lossChart = null;
	accChart = null;
};

const resizeCharts = () => {
	lossChart?.resize();
	accChart?.resize();
	archEvolutionRef.value?.resize();
	sampleMetricsRef.value?.resize();
	optimizationCurveRef.value?.resize();
};

const setupResizeObserver = () => {
	resizeObserver?.disconnect();
	if (typeof ResizeObserver === 'undefined') return;
	resizeObserver = new ResizeObserver(() => resizeCharts());
	[lossChartRef, accChartRef].forEach((r) => {
		if (r.value) resizeObserver!.observe(r.value);
	});
	const heatEl = archEvolutionRef.value?.getChartElement?.();
	if (heatEl) resizeObserver.observe(heatEl);
	const sampleEl = sampleMetricsRef.value?.getChartElement?.();
	if (sampleEl) resizeObserver.observe(sampleEl);
};

const isActive = computed(() => ['pending', 'running'].includes(task.value?.status));
const paramDisplayList = computed(() =>
	buildParamDisplayList(task.value?.params, task.value?.algorithm_params_schema),
);

const phases = computed(() => Array.from(new Set(metrics.value.map((m: any) => m.phase || 'search'))));
const activePhase = ref('search');
const phaseMetrics = computed(() => metrics.value.filter((m: any) => (m.phase || 'search') === activePhase.value));
const phaseLabel = (p: string) => (p === 'retrain' ? '重训评估' : '架构搜索');

const exporting = ref(false);
const retraining = ref(false);
const canExport = computed(() => !!(result.value || metrics.value.length));
const algorithmCode = computed(() => task.value?.algorithm_code as string | undefined);
const searchPreset = computed(() =>
	inferSearchPreset(algoCaps.value, task.value?.params as Record<string, any>, algorithmCode.value),
);
const searchPresetLabel = computed(() => getPresetLabels(undefined, algorithmCode.value)[searchPreset.value] || searchPreset.value);
const showSampleMetrics = computed(() => hasFeature(algoCaps.value, 'sample_metrics', algorithmCode.value));
const sampleSearchVizMode = computed(() => resolveSampleSearchVizMode(algoCaps.value, algorithmCode.value));
const archAnalysisAlert = computed(() =>
	showSampleMetrics.value ? getArchAnalysisAlert(sampleSearchVizMode.value) : null,
);
const showMultiObjectivePareto = computed(() => hasMultiObjectiveSearchPoints(metrics.value));
const showArchEvolution = computed(
	() =>
		hasFeature(algoCaps.value, 'metric_extra', algorithmCode.value) &&
		hasDartsAlphaMetrics(metrics.value).length > 0,
);
const isSampleSearchPhase = computed(() => showSampleMetrics.value && activePhase.value === 'search');
// 零成本代理: best_acc/val_acc 存的是代理分数(非精度), 展示时不得带 %
const isZeroCostSearch = computed(
	() => sampleSearchVizMode.value === 'zero_cost' || isZeroCostResult(result.value),
);
const isZeroCostSearchPhase = computed(() => isZeroCostSearch.value && activePhase.value === 'search');
const sampleSearchChartHint = computed(() => {
	if (!isSampleSearchPhase.value) return '';
	const hasProbe = phaseMetrics.value.some((m) => metricHasProbeValAcc(m));
	const probeNote = hasProbe ? '预热步验证准确率为随机 probe 架构估计, 非固定架构, 仅供参考。' : '';
	const mode = sampleSearchVizMode.value;
	if (mode === 'zero_cost') {
		return '架构搜索: 零成本代理无需训练, 每步记录的是代理分数(非精度), 纵轴为分数而非百分比; 最终性能请看「重训评估」阶段。';
	}
	if (mode === 'rl_controller' || mode === 'rl_episode') {
		return `架构搜索: 预热阶段有训练/验证曲线; 控制器阶段每步会训练共享权重并验证子架构, 训练曲线照常记录。${probeNote}重训评估每轮均有完整训练指标。`;
	}
	if (mode === 'evolution') {
		return `架构搜索: 预热有训练曲线; 初始种群与进化轮次主要在验证集评估候选架构。${probeNote}重训评估每轮均有完整训练指标。`;
	}
	return `架构搜索: 预热阶段有训练损失/准确率; 采样阶段仅在验证集评估随机架构, 故无训练曲线。${probeNote}重训评估每轮均有完整训练指标。`;
});
const showTrainSeriesInChart = computed(() => {
	if (activePhase.value === 'retrain') return true;
	return phaseMetrics.value.filter((m) => m.train_loss != null && m.train_loss !== '').length > 1;
});
const algoCaps = computed(() => getTaskCapabilities(task.value));
const showRetrainPresets = computed(() => hasPresets(algoCaps.value));
const showArchViz = computed(() => hasFeature(algoCaps.value, 'arch_viz'));
const canRetrain = computed(
	() =>
		taskSupportsRetrain(task.value, result.value) &&
		!isActive.value &&
		!['pending', 'running'].includes(task.value?.status),
);

const retrainSamePreset = async () => {
	if (!task.value) return;
	const { params } = retrainParamsFromSearch(task.value.params, algoCaps.value, algorithmCode.value);
	try {
		await ElMessageBox.confirm(
			`将按与搜索相同的参数档位「${searchPresetLabel.value}」提交重训, 用测试集评估架构。`,
			'按相同档位重训',
			{ type: 'info', confirmButtonText: '确定', cancelButtonText: '取消' },
		);
	} catch (e) {
		return;
	}
	retraining.value = true;
	try {
		await RetrainTask(task.value.id, params);
		ElMessage.success('重训任务已提交执行');
		emit('refresh', task.value.id);
		visible.value = false;
	} catch (e) {
		// 后端校验失败已由拦截器提示
	} finally {
		retraining.value = false;
	}
};

const exportBundle = async () => {
	if (!task.value) return;
	exporting.value = true;
	try {
		const res: any = await ExportTask(task.value.id);
		const blob: Blob = res.data instanceof Blob ? res.data : new Blob([res.data], { type: 'application/zip' });
		if (blob.type && blob.type.includes('application/json')) {
			ElMessage.warning('暂无可导出内容');
			return;
		}
		const disp = res.headers?.['content-disposition'] || '';
		const star = /filename\*=UTF-8''([^;]+)/.exec(disp);
		const plain = /filename="?([^";]+)"?/.exec(disp);
		const name = star ? decodeURIComponent(star[1]) : plain ? plain[1] : `NAS-task-${task.value.id}.zip`;
		const elink = document.createElement('a');
		elink.href = URL.createObjectURL(blob);
		elink.download = name;
		elink.click();
		URL.revokeObjectURL(elink.href);
		ElMessage.success('结果包已开始下载');
	} catch (e) {
		ElMessage.error('导出失败');
	} finally {
		exporting.value = false;
	}
};

const statusTagType = (status: string) => {
	const map: Record<string, string> = { pending: 'info', running: 'primary', success: 'success', failed: 'danger', cancelled: 'warning' };
	return map[status] || 'info';
};

const archImageUrl = computed(() => (result.value?.arch_image ? getBaseURL('media/' + result.value.arch_image) : ''));
const modelUrl = computed(() => (result.value?.model_path ? getBaseURL('media/' + result.value.model_path) : ''));
const onnxUrl = computed(() => {
	const rel = result.value?.artifacts?.onnx;
	return rel ? getBaseURL('media/' + rel) : '';
});

const renderArch = async () => {
	if (!result.value?.id) return;
	const res: any = await RenderArch(result.value.id);
	if (result.value && res.data?.arch_image) result.value.arch_image = res.data.arch_image;
};

const renderCharts = () => {
	if (!accChartRef.value || !phaseMetrics.value.length) return;
	accChart = ensureChart(accChartRef.value, accChart);
	const data = phaseMetrics.value;
	const epochs = data.map((m) => m.epoch);
	const suffix = activePhase.value === 'retrain' ? '(重训评估)' : '(架构搜索)';
	const xName = isSampleSearchPhase.value ? '步' : '轮次';
	const chartGrid = { left: 50, right: 48, top: 50, bottom: 30, containLabel: true };
	const xAxisBase = { type: 'category' as const, nameLocation: 'end' as const, nameGap: 8, data: epochs };
	// 零成本代理搜索不产生损失指标, 隐藏损失曲线; val_acc 实为代理分数, 纵轴不带 %
	const proxyMode = isZeroCostSearchPhase.value;
	const accMetricName = proxyMode ? '代理分数' : '验证准确率';
	const accLegend = showTrainSeriesInChart.value ? ['训练准确率', accMetricName] : [accMetricName];
	const accSeries: echarts.SeriesOption[] = [];
	if (showTrainSeriesInChart.value) {
		accSeries.push({
			name: '训练准确率',
			type: 'line',
			smooth: true,
			connectNulls: false,
			data: data.map((m) => m.train_acc),
		});
	}
	accSeries.push({
		name: accMetricName,
		type: 'line',
		smooth: true,
		data: data.map((m) => ({
			value: m.val_acc,
			symbol: metricHasProbeValAcc(m) ? 'diamond' : 'circle',
			symbolSize: metricHasProbeValAcc(m) ? 10 : 4,
		})),
	});
	if (!proxyMode && lossChartRef.value) {
		lossChart = ensureChart(lossChartRef.value, lossChart);
		const lossLegend = showTrainSeriesInChart.value ? ['训练损失', '验证损失'] : ['验证损失'];
		const lossSeries: echarts.SeriesOption[] = [];
		if (showTrainSeriesInChart.value) {
			lossSeries.push({
				name: '训练损失',
				type: 'line',
				smooth: true,
				connectNulls: false,
				data: data.map((m) => m.train_loss),
			});
		}
		lossSeries.push({
			name: '验证损失',
			type: 'line',
			smooth: true,
			data: data.map((m) => m.val_loss),
		});
		lossChart.setOption(
			{
				title: { text: '损失曲线' + (phases.value.length > 1 ? suffix : ''), textStyle: { fontSize: 14 } },
				tooltip: { trigger: 'axis' },
				legend: { data: lossLegend },
				grid: chartGrid,
				xAxis: { ...xAxisBase, name: xName },
				yAxis: { type: 'value', name: '损失' },
				series: lossSeries,
			},
			{ notMerge: true },
		);
	}
	accChart.setOption(
		{
			title: {
				text: (proxyMode ? '代理分数曲线' : '准确率曲线') + (phases.value.length > 1 ? suffix : ''),
				textStyle: { fontSize: 14 },
			},
			tooltip: { trigger: 'axis' },
			legend: { data: accLegend },
			grid: chartGrid,
			xAxis: { ...xAxisBase, name: xName },
			yAxis: { type: 'value', name: proxyMode ? '代理分数' : '准确率(%)' },
			series: accSeries,
		},
		{ notMerge: true },
	);
	resizeCharts();
};

const refreshCharts = async () => {
	await nextTick();
	if (activeTab.value === 'overview') {
		await optimizationCurveRef.value?.refresh();
	}
	if (activeTab.value === 'charts' && phaseMetrics.value.length) renderCharts();
	if (activeTab.value === 'arch') {
		await archEvolutionRef.value?.refresh();
		await multiObjectiveParetoRef.value?.render();
		await sampleMetricsRef.value?.refresh();
		await baselineCompareRef.value?.refresh();
	}
};

const syncLogExpanded = (row?: NasTask | null) => {
	if (!row) {
		logExpanded.value = [];
		return;
	}
	if (row.status === 'failed') {
		logExpanded.value = ['logs'];
		return;
	}
	if (['pending', 'running'].includes(row.status)) {
		logExpanded.value = [];
		return;
	}
};

const onTabChange = (name: string | number) => {
	if (name === 'logs') {
		logExpanded.value = ['logs'];
	}
	refreshCharts();
};

watch(activePhase, () => refreshCharts());

const poll = async () => {
	if (!task.value) return;
	const id = task.value.id;
	const previousStatus = pollPreviousStatus ?? task.value.status;
	try {
		const [taskRes, metricRes, resultRes]: any = await Promise.all([GetObj(id), GetMetrics(id), GetResult(id)]);
		task.value = { ...task.value, ...(taskRes.data || {}) };
		syncLogExpanded(task.value);
		const nextMetrics = metricRes.data || [];
		if (nextMetrics.length || !metrics.value.length) metrics.value = nextMetrics;
		result.value = (resultRes.data || [])[0] || null;
		await refreshCharts();
		if (!isActive.value) {
			notifyTaskFinishedIfNeeded(task.value, previousStatus);
			emit('refresh', id);
			stop();
		}
		pollPreviousStatus = task.value.status;
	} catch (e) {
		// 单次轮询失败忽略
	}
};

const stop = () => {
	if (timer) {
		clearInterval(timer);
		timer = null;
	}
};

const onClose = () => {
	stop();
	resizeObserver?.disconnect();
	resizeObserver = null;
	disposeCharts();
	emit('closed');
};

const onDrawerOpen = () => {
	disposeCharts();
};

const onDrawerOpened = () => {
	setupResizeObserver();
	refreshCharts();
};

const ensureParamsSchema = async (row: NasTask): Promise<NasTask> => {
	if (row.algorithm_params_schema || !row.algorithm) return row;
	try {
		const res: any = await GetAlgorithms();
		const algo = (res.data || []).find((a: any) => a.id === row.algorithm);
		if (algo?.params_schema) {
			return { ...row, algorithm_params_schema: algo.params_schema };
		}
	} catch (e) {
		// 拉取失败时仍展示英文键名
	}
	return row;
};

const open = async (row: any, opts?: { tab?: string }) => {
	if (!row?.id) {
		ElMessage.warning('任务数据无效');
		return;
	}
	try {
		task.value = await ensureParamsSchema(row);
		metrics.value = [];
		result.value = null;
		pollPreviousStatus = row.status;
		syncLogExpanded(row);
		disposeCharts();
		activePhase.value = row.current_phase === 'retrain' ? 'retrain' : 'search';
		const nextTab = opts?.tab && DETAIL_TABS.has(opts.tab) ? opts.tab : 'overview';
		activeTab.value = nextTab;
		visible.value = true;
		stop();
		if (['pending', 'running'].includes(row.status)) {
			ensureTaskNotifyPermission();
		}
		await poll();
		if (isActive.value) timer = setInterval(poll, 3000);
	} catch (e) {
		console.error('open task detail failed', e);
		ElMessage.error('打开任务详情失败, 请刷新页面后重试');
	}
};

onBeforeUnmount(() => {
	onClose();
});

defineExpose({ open });
</script>

<style scoped>
.error-log-tail {
	margin-top: 8px;
	padding: 8px;
	background: #fef0f0;
	border-radius: 4px;
	font-size: 12px;
	max-height: 200px;
	overflow: auto;
	white-space: pre-wrap;
	color: #606266;
}
.live-hint {
	margin-left: 8px;
	color: #67c23a;
	font-size: 12px;
}
.stat-hint {
	margin-left: 8px;
	color: #909399;
	font-size: 12px;
}
.arch-alert,
.chart-hint {
	margin-bottom: 12px;
}
.phase-switch {
	margin-bottom: 12px;
}
.detail-body {
	padding: 0 12px;
	box-sizing: border-box;
}
.task-detail-drawer :deep(.el-drawer__body) {
	overflow-x: hidden;
}
.drawer-head {
	display: flex;
	align-items: center;
	justify-content: space-between;
	width: 100%;
	padding-right: 28px;
}
.drawer-actions {
	display: flex;
	align-items: center;
	gap: 8px;
}
.overview-kpi {
	display: grid;
	grid-template-columns: repeat(4, minmax(0, 1fr));
	gap: 12px;
	margin-top: 16px;
}
.kpi-item {
	padding: 12px 14px;
	border-radius: 10px;
	background: var(--el-fill-color-light);
}
.kpi-label {
	font-size: 12px;
	color: var(--el-text-color-secondary);
	margin-bottom: 4px;
}
.kpi-value {
	font-size: 20px;
	font-weight: 700;
	font-variant-numeric: tabular-nums;
}
.genotype-text {
	font-family: monospace;
	white-space: pre-wrap;
	word-break: break-all;
}
.detail-log-collapse {
	margin-top: 16px;
	border-radius: 10px;
	overflow: hidden;

	&__title {
		font-weight: 600;
		font-size: 14px;
	}
}

@media (max-width: 900px) {
	.overview-kpi {
		grid-template-columns: repeat(2, minmax(0, 1fr));
	}
}
</style>
