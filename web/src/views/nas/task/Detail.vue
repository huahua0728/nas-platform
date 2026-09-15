<template>
	<el-drawer v-model="visible" size="55%" @open="onDrawerOpen" @opened="onDrawerOpened" @close="onClose">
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
			<el-descriptions :column="2" border>
				<el-descriptions-item label="任务名称">{{ task.task_name }}</el-descriptions-item>
				<el-descriptions-item label="状态">
					<el-tag :type="statusTagType(task.status)">{{ task.status_label || task.status }}</el-tag>
					<span v-if="isActive" class="live-hint">实时更新中…</span>
				</el-descriptions-item>
				<el-descriptions-item label="算法">{{ task.algorithm_name }}</el-descriptions-item>
				<el-descriptions-item label="数据集">{{ task.dataset_name }}</el-descriptions-item>
				<el-descriptions-item label="当前阶段">
					<el-tag :type="task.current_phase === 'retrain' ? 'success' : 'primary'" size="small">
						{{ task.current_phase === 'retrain' ? '重训评估' : '架构搜索' }}
					</el-tag>
				</el-descriptions-item>
				<el-descriptions-item label="轮次">{{ task.current_epoch }} / {{ task.phase_total_epochs || task.total_epochs }}</el-descriptions-item>
				<el-descriptions-item label="进度">{{ Math.round(task.progress || 0) }}%</el-descriptions-item>
				<el-descriptions-item label="创建时间" :span="2">{{ task.create_datetime }}</el-descriptions-item>
				<el-descriptions-item label="任务参数" :span="2">
					<el-tag v-for="(v, k) in task.params" :key="k" style="margin-right: 6px; margin-bottom: 4px">
						{{ k }}: {{ v }}
					</el-tag>
				</el-descriptions-item>
				<el-descriptions-item v-if="task.error_msg || task.error_msg_display" label="错误信息" :span="2">
					<span style="color: #f56c6c; white-space: pre-wrap">{{ task.error_msg_display || task.error_msg }}</span>
					<pre v-if="task.error_log_tail" class="error-log-tail">{{ task.error_log_tail }}</pre>
				</el-descriptions-item>
			</el-descriptions>

			<el-divider content-position="left">训练曲线</el-divider>
			<!-- 同一任务可能先后经历 架构搜索/重训评估 两个阶段, 指标分阶段查看 -->
			<el-radio-group v-if="phases.length > 1" v-model="activePhase" size="small" style="margin-bottom: 12px">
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
				<div ref="lossChartRef" style="height: 260px"></div>
				<div ref="accChartRef" style="height: 260px"></div>
			</div>

			<el-alert
				v-if="showSampleMetrics && !showArchEvolution"
				type="info"
				:closable="false"
				show-icon
				class="chart-hint"
				title="本算法使用随机采样搜索, 无 alpha 架构演化"
				description="请查看下方「采样架构评估」柱状图了解各候选架构精度。"
			/>
			<DartsArchEvolution v-if="showArchEvolution" ref="archEvolutionRef" :metrics="metrics" />

			<!-- 采样架构柱状图: sample_metrics 能力且含采样步指标时显示 -->
			<SampleMetricsChart
				ref="sampleMetricsRef"
				:metrics="metrics"
				:result="result"
				:show-sample-metrics="showSampleMetrics"
			/>

			<BaselineCompare ref="baselineCompareRef" :task-id="task?.id" />

			<el-divider content-position="left">搜索结果</el-divider>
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
				<el-descriptions-item label="搜索最优准确率">{{ result.best_acc }}%</el-descriptions-item>
				<el-descriptions-item label="搜索最优轮次">{{ result.best_epoch }}</el-descriptions-item>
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
				<el-descriptions-item v-if="result.genotype_text" label="架构(genotype)" :span="2">
					<div style="font-family: monospace; white-space: pre-wrap; word-break: break-all">{{ result.genotype_text }}</div>
				</el-descriptions-item>
				<el-descriptions-item v-else-if="result.result_summary" label="结果摘要" :span="2">
					<div style="white-space: pre-wrap; word-break: break-all">{{ result.result_summary }}</div>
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
		</template>
	</el-drawer>
</template>

<script lang="ts" setup>
import { ref, computed, watch, nextTick, onBeforeUnmount } from 'vue';
import * as echarts from 'echarts';
import { getBaseURL } from '/@/utils/baseUrl';
import { GetObj, GetMetrics, GetResult, RenderArch, ExportTask, RetrainTask } from './api';
import { ElMessage, ElMessageBox } from 'element-plus';
import DartsArchEvolution from './DartsArchEvolution.vue';
import SampleMetricsChart from './SampleMetricsChart.vue';
import BaselineCompare from './BaselineCompare.vue';
import { hasDartsAlphaMetrics } from './arch';
import { getTaskCapabilities, hasFeature, hasPresets, taskSupportsRetrain } from './capabilities';
import { ensureTaskNotifyPermission, notifyTaskFinishedIfNeeded } from '../shared/taskNotify';
import { metricHasProbeValAcc } from './sampleMetrics';
import { getPresetLabels, inferSearchPreset, retrainParamsFromSearch } from './presets';
import type { NasMetric, NasResult, NasTask } from './types';

const emit = defineEmits(['refresh']);
const visible = ref(false);
const task = ref<NasTask | null>(null);
const metrics = ref<NasMetric[]>([]);
const result = ref<NasResult | null>(null);
const lossChartRef = ref<HTMLElement>();
const accChartRef = ref<HTMLElement>();
const archEvolutionRef = ref<InstanceType<typeof DartsArchEvolution> | null>(null);
const sampleMetricsRef = ref<InstanceType<typeof SampleMetricsChart> | null>(null);
const baselineCompareRef = ref<InstanceType<typeof BaselineCompare> | null>(null);
let lossChart: echarts.ECharts | null = null;
let accChart: echarts.ECharts | null = null;
let timer: ReturnType<typeof setInterval> | null = null;
let resizeObserver: ResizeObserver | null = null;
let pollPreviousStatus: string | null = null;

/** 容器被 v-if 重建或抽屉关闭后, 旧实例仍绑在已销毁 DOM 上会导致空白, 需检测并重建 */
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
	lossChart = null;
	accChart = null;
};

const resizeCharts = () => {
	lossChart?.resize();
	accChart?.resize();
	archEvolutionRef.value?.resize();
	sampleMetricsRef.value?.resize();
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

// 指标按阶段(架构搜索/重训评估)分组查看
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
const showArchEvolution = computed(
	() =>
		hasFeature(algoCaps.value, 'metric_extra', algorithmCode.value) &&
		hasDartsAlphaMetrics(metrics.value).length > 0,
);
const isSampleSearchPhase = computed(() => showSampleMetrics.value && activePhase.value === 'search');
/** 采样搜索: 采样阶段不做训练, 快速验证时训练曲线可能只有 1 个点 */
const sampleSearchChartHint = computed(() => {
	if (!isSampleSearchPhase.value) return '';
	const hasProbe = phaseMetrics.value.some((m) => metricHasProbeValAcc(m));
	const probeNote = hasProbe ? '预热步 val acc 为随机 probe 架构估计, 非固定架构, 仅供参考。' : '';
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
	const { preset, params } = retrainParamsFromSearch(task.value.params, algoCaps.value, algorithmCode.value);
	try {
		await ElMessageBox.confirm(
			`将按与搜索相同的参数档位「${searchPresetLabel}」提交重训, 用测试集评估架构。`,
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
		emit('refresh');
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
		const name = star ? decodeURIComponent(star[1]) : plain ? plain[1] : `nas-task-${task.value.id}.zip`;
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

// 架构图完整URL: 后端存的是media下的相对路径, 前端拼上API基地址
const archImageUrl = computed(() => (result.value?.arch_image ? getBaseURL('media/' + result.value.arch_image) : ''));

// 重训模型权重下载URL(重训完成后生成)
const modelUrl = computed(() => (result.value?.model_path ? getBaseURL('media/' + result.value.model_path) : ''));
const onnxUrl = computed(() => {
	const rel = result.value?.artifacts?.onnx;
	return rel ? getBaseURL('media/' + rel) : '';
});

// 历史任务补图: 调后端从已存genotype重新渲染
const renderArch = async () => {
	if (!result.value?.id) return;
	const res: any = await RenderArch(result.value.id);
	if (result.value && res.data?.arch_image) result.value.arch_image = res.data.arch_image;
};

const renderCharts = () => {
	if (!lossChartRef.value || !accChartRef.value || !phaseMetrics.value.length) return;
	lossChart = ensureChart(lossChartRef.value, lossChart);
	accChart = ensureChart(accChartRef.value, accChart);
	const data = phaseMetrics.value;
	const epochs = data.map((m) => m.epoch);
	const suffix = activePhase.value === 'retrain' ? '(重训评估)' : '(架构搜索)';
	const xName = isSampleSearchPhase.value ? 'step' : 'epoch';
	const lossLegend = showTrainSeriesInChart.value ? ['训练损失', '验证损失'] : ['验证损失'];
	const accLegend = showTrainSeriesInChart.value ? ['训练准确率', '验证准确率'] : ['验证准确率'];
	const lossSeries: echarts.SeriesOption[] = [];
	const accSeries: echarts.SeriesOption[] = [];
	if (showTrainSeriesInChart.value) {
		lossSeries.push({
			name: '训练损失',
			type: 'line',
			smooth: true,
			connectNulls: false,
			data: data.map((m) => m.train_loss),
		});
		accSeries.push({
			name: '训练准确率',
			type: 'line',
			smooth: true,
			connectNulls: false,
			data: data.map((m) => m.train_acc),
		});
	}
	lossSeries.push({
		name: '验证损失',
		type: 'line',
		smooth: true,
		data: data.map((m) => m.val_loss),
	});
	accSeries.push({
		name: '验证准确率',
		type: 'line',
		smooth: true,
		data: data.map((m) => ({
			value: m.val_acc,
			symbol: metricHasProbeValAcc(m) ? 'diamond' : 'circle',
			symbolSize: metricHasProbeValAcc(m) ? 10 : 4,
		})),
	});
	lossChart.setOption(
		{
			title: { text: '损失曲线' + (phases.value.length > 1 ? suffix : ''), textStyle: { fontSize: 14 } },
			tooltip: { trigger: 'axis' },
			legend: { data: lossLegend },
			grid: { left: 50, right: 20, top: 50, bottom: 30 },
			xAxis: { type: 'category', name: xName, data: epochs },
			yAxis: { type: 'value', name: 'loss' },
			series: lossSeries,
		},
		{ notMerge: true }
	);
	accChart.setOption(
		{
			title: { text: '准确率曲线' + (phases.value.length > 1 ? suffix : ''), textStyle: { fontSize: 14 } },
			tooltip: { trigger: 'axis' },
			legend: { data: accLegend },
			grid: { left: 50, right: 20, top: 50, bottom: 30 },
			xAxis: { type: 'category', name: xName, data: epochs },
			yAxis: { type: 'value', name: 'acc(%)' },
			series: accSeries,
		},
		{ notMerge: true }
	);
	resizeCharts();
};

const refreshCharts = async () => {
	await nextTick();
	if (phaseMetrics.value.length) renderCharts();
	await archEvolutionRef.value?.refresh();
	await sampleMetricsRef.value?.refresh();
	await baselineCompareRef.value?.refresh();
};

// 切换阶段后重绘曲线(图表容器可能刚被渲染, 需等待nextTick)
watch(activePhase, () => refreshCharts());

// 轮询刷新: 任务运行中时每3秒拉取最新状态/指标/结果并重绘曲线, 结束后停止
const poll = async () => {
	if (!task.value) return;
	const id = task.value.id;
	const previousStatus = pollPreviousStatus ?? task.value.status;
	try {
		const [taskRes, metricRes, resultRes]: any = await Promise.all([GetObj(id), GetMetrics(id), GetResult(id)]);
		task.value = { ...task.value, ...(taskRes.data || {}) };
		const nextMetrics = metricRes.data || [];
		// 单次请求异常返回空数组时保留已有曲线, 避免 v-show 切换后图表实例绑错 DOM
		if (nextMetrics.length || !metrics.value.length) metrics.value = nextMetrics;
		result.value = (resultRes.data || [])[0] || null;
		await refreshCharts();
		if (!isActive.value) {
			notifyTaskFinishedIfNeeded(task.value, previousStatus);
			emit('refresh');
			stop();
		}
		pollPreviousStatus = task.value.status;
	} catch (e) {
		// 单次轮询失败忽略, 下次继续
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
};

const onDrawerOpen = () => {
	disposeCharts();
};

const onDrawerOpened = () => {
	setupResizeObserver();
	refreshCharts();
};

const open = async (row: any) => {
	if (!row?.id) {
		ElMessage.warning('任务数据无效');
		return;
	}
	try {
		task.value = row;
		metrics.value = [];
		result.value = null;
		pollPreviousStatus = row.status;
		disposeCharts();
		activePhase.value = row.current_phase === 'retrain' ? 'retrain' : 'search';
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
</style>
