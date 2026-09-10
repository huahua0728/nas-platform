<template>
	<el-drawer v-model="visible" size="55%" @close="stop">
		<template #header>
			<div class="drawer-head">
				<span>任务详情</span>
				<div class="drawer-actions">
					<el-button
						v-if="canRetrain"
						type="success"
						size="small"
						:loading="retraining"
						@click="retrainSamePreset"
					>
						按{{ DARTS_PRESET_LABELS[searchPreset] }}重训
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
				<el-descriptions-item v-if="task.error_msg" label="错误信息" :span="2">
					<span style="color: #f56c6c">{{ task.error_msg }}</span>
				</el-descriptions-item>
			</el-descriptions>

			<el-divider content-position="left">训练曲线</el-divider>
			<!-- 同一任务可能先后经历 架构搜索/重训评估 两个阶段, 指标分阶段查看 -->
			<el-radio-group v-if="phases.length > 1" v-model="activePhase" size="small" style="margin-bottom: 12px">
				<el-radio-button v-for="p in phases" :key="p" :value="p">{{ phaseLabel(p) }}</el-radio-button>
			</el-radio-group>
			<el-empty v-if="!phaseMetrics.length" description="暂无训练指标" :image-size="60" />
			<template v-else>
				<div ref="lossChartRef" style="height: 260px"></div>
				<div ref="accChartRef" style="height: 260px"></div>
			</template>

			<!-- 架构演化: 搜索期每轮保存的 alpha softmax, 看哪类算子/哪条边逐渐占优 -->
			<template v-if="hasAlphas">
				<el-divider content-position="left">架构演化</el-divider>
				<p class="arch-hint">
					DARTS 在每个细胞的每条边上同时保留 8 种候选算子, 用可学习权重(alpha)决定谁留下。
					这张图就是这些权重随搜索轮次的变化。快速验证只有几轮、每轮几个 batch, 权重几乎还是均匀的 12.5%, 看起来会很平; 中间档(15 轮)权重会开始分开; 标准配置多训几十轮后, 占优算子才会明显抬头。
				</p>
				<el-alert
					v-if="alphaBarelyMoved"
					type="info"
					:closable="false"
					show-icon
					class="arch-alert"
					title="当前权重几乎还没拉开(各算子约 12.5%), 这是快速验证的正常现象, 不是图坏了。"
				/>
				<div style="display: flex; gap: 12px; align-items: center; margin-bottom: 12px; flex-wrap: wrap">
					<el-radio-group v-if="heatView !== 'cell'" v-model="heatCell" size="small">
						<el-radio-button value="normal">normal细胞</el-radio-button>
						<el-radio-button value="reduce">reduce细胞</el-radio-button>
					</el-radio-group>
					<el-radio-group v-model="heatView" size="small">
						<el-radio-button value="cell">本轮离散架构</el-radio-button>
						<el-radio-button value="op">算子权重</el-radio-button>
						<el-radio-button value="edge">各边胜出算子</el-radio-button>
					</el-radio-group>
					<span style="color: #909399; font-size: 12px">{{ heatViewHint }}</span>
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
					<p class="arch-hint">与论文相同: 每个中间节点留下 2 条最强入边, 每条边取除 none 外概率最高的算子。</p>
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

			<el-divider content-position="left">搜索结果</el-divider>
			<el-alert
				v-if="canRetrain && result.eval_best_acc == null"
				type="success"
				:closable="false"
				show-icon
				class="arch-alert"
				:title="`搜索已完成。对比请看重训测试集精度, 可点右上角「按${DARTS_PRESET_LABELS[searchPreset]}重训」。`"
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
				<el-descriptions-item label="架构(genotype)" :span="2">
					<div style="font-family: monospace; white-space: pre-wrap; word-break: break-all">{{ result.genotype_text }}</div>
				</el-descriptions-item>
				<el-descriptions-item label="架构图" :span="2">
					<el-image
						v-if="archImageUrl"
						:src="archImageUrl"
						:preview-src-list="[archImageUrl]"
						fit="contain"
						style="max-width: 100%; max-height: 420px"
					/>
					<el-button v-else size="small" type="primary" @click="renderArch">生成架构图</el-button>
				</el-descriptions-item>
				<el-descriptions-item v-if="modelUrl" label="重训模型权重" :span="2">
					<el-link type="primary" :href="modelUrl" target="_blank" :underline="false">
						下载模型文件(.pth)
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
import { alphasToGenotype, fromNodeLabel, genotypePlainText, groupGeneByNode } from './arch';
import { DARTS_PRESET_LABELS, inferDartsSearchPreset, retrainParamsFromSearch } from './presets';

const emit = defineEmits(['refresh']);
const visible = ref(false);
const task = ref<any>(null);
const metrics = ref<any[]>([]);
const result = ref<any>(null);
const lossChartRef = ref();
const accChartRef = ref();
let lossChart: any = null;
let accChart: any = null;
let timer: any = null;

const isActive = computed(() => ['pending', 'running'].includes(task.value?.status));

// 指标按阶段(架构搜索/重训评估)分组查看
const phases = computed(() => Array.from(new Set(metrics.value.map((m: any) => m.phase || 'search'))));
const activePhase = ref('search');
const phaseMetrics = computed(() => metrics.value.filter((m: any) => (m.phase || 'search') === activePhase.value));
const phaseLabel = (p: string) => (p === 'retrain' ? '重训评估' : '架构搜索');

// ============ 架构演化热力图 ============
const heatChartRef = ref();
let heatChart: any = null;
const heatCell = ref<'normal' | 'reduce'>('normal');
const heatView = ref<'cell' | 'op' | 'edge'>('cell');
const cellEpoch = ref(1);
const cellKinds = [
	{ key: 'normal' as const, title: 'Normal Cell' },
	{ key: 'reduce' as const, title: 'Reduce Cell' },
];
const exporting = ref(false);
const retraining = ref(false);
const canExport = computed(() => !!(result.value || metrics.value.length));
const searchPreset = computed(() => inferDartsSearchPreset(task.value?.params));
const canRetrain = computed(
	() =>
		!!result.value?.genotype &&
		!isActive.value &&
		!['pending', 'running'].includes(task.value?.status),
);

// 含alpha快照的搜索期指标(每轮一份softmax概率矩阵)
const alphaMetrics = computed(() =>
	metrics.value.filter((m: any) => (m.phase || 'search') === 'search' && m.extra?.alphas?.normal)
);
const hasAlphas = computed(() => alphaMetrics.value.length > 0);
const heatViewHint = computed(() => {
	if (heatView.value === 'cell') return '这一轮按 DARTS 规则离散化后的 cell, 比权重折线更接近论文里的架构图';
	if (heatView.value === 'op') return '8 种算子在全部边上的平均概率, 哪条线抬头谁就更可能被留下';
	return '每条边每轮概率最高的算子(argmax), 颜色稳定下来表示这条边收敛了';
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

// DARTS细胞14条边: 中间节点2~5分别接收其前所有节点的输入
const edgeLabels = (() => {
	const labels: string[] = [];
	for (let i = 0; i < 4; i++) for (let n = 0; n < 2 + i; n++) labels.push(`${n}→${i + 2}`);
	return labels;
})();

// 边级演化视图的8种算子配色(与算子一一对应)
const OP_COLORS = ['#909399', '#f56c6c', '#e6a23c', '#67c23a', '#409eff', '#7c4dff', '#00bcd4', '#f06292'];

const renderHeatmap = () => {
	if (!heatChartRef.value || !hasAlphas.value) return;
	if (!heatChart) heatChart = echarts.init(heatChartRef.value);
	else heatChart.resize();
	const ms = alphaMetrics.value;
	const epochs = ms.map((m: any) => m.epoch);
	const ops: string[] = ms[0].extra.alphas.ops || [];
	if (heatView.value === 'op') {
		const { series } = opAverages.value;
		heatChart.setOption(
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
	heatChart.setOption(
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

const retrainSamePreset = async () => {
	if (!task.value) return;
	const { preset, params } = retrainParamsFromSearch(task.value.params);
	try {
		await ElMessageBox.confirm(
			`将按搜索同档「${DARTS_PRESET_LABELS[preset]}」提交重训, 用测试集评估架构。`,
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

// 历史任务补图: 调后端从已存genotype重新渲染
const renderArch = async () => {
	if (!result.value?.id) return;
	const res: any = await RenderArch(result.value.id);
	if (result.value && res.data?.arch_image) result.value.arch_image = res.data.arch_image;
};

const renderCharts = () => {
	if (!lossChartRef.value || !accChartRef.value) return;
	if (!lossChart) lossChart = echarts.init(lossChartRef.value);
	if (!accChart) accChart = echarts.init(accChartRef.value);
	const data = phaseMetrics.value;
	const epochs = data.map((m) => m.epoch);
	const suffix = activePhase.value === 'retrain' ? '(重训评估)' : '(架构搜索)';
	lossChart.setOption(
		{
			title: { text: '损失曲线' + (phases.value.length > 1 ? suffix : ''), textStyle: { fontSize: 14 } },
			tooltip: { trigger: 'axis' },
			legend: { data: ['训练损失', '验证损失'] },
			grid: { left: 50, right: 20, top: 50, bottom: 30 },
			xAxis: { type: 'category', name: 'epoch', data: epochs },
			yAxis: { type: 'value', name: 'loss' },
			series: [
				{ name: '训练损失', type: 'line', smooth: true, data: data.map((m) => m.train_loss) },
				{ name: '验证损失', type: 'line', smooth: true, data: data.map((m) => m.val_loss) },
			],
		},
		{ notMerge: true }
	);
	accChart.setOption(
		{
			title: { text: '准确率曲线' + (phases.value.length > 1 ? suffix : ''), textStyle: { fontSize: 14 } },
			tooltip: { trigger: 'axis' },
			legend: { data: ['训练准确率', '验证准确率'] },
			grid: { left: 50, right: 20, top: 50, bottom: 30 },
			xAxis: { type: 'category', name: 'epoch', data: epochs },
			yAxis: { type: 'value', name: 'acc(%)' },
			series: [
				{ name: '训练准确率', type: 'line', smooth: true, data: data.map((m) => m.train_acc) },
				{ name: '验证准确率', type: 'line', smooth: true, data: data.map((m) => m.val_acc) },
			],
		},
		{ notMerge: true }
	);
};

// 切换阶段后重绘曲线(图表容器可能刚被渲染, 需等待nextTick)
watch(activePhase, async () => {
	await nextTick();
	if (phaseMetrics.value.length) renderCharts();
});

// 轮询刷新: 任务运行中时每3秒拉取最新状态/指标/结果并重绘曲线, 结束后停止
const poll = async () => {
	if (!task.value) return;
	const id = task.value.id;
	try {
		const [taskRes, metricRes, resultRes]: any = await Promise.all([GetObj(id), GetMetrics(id), GetResult(id)]);
		task.value = { ...task.value, ...(taskRes.data || {}) };
		metrics.value = metricRes.data || [];
		result.value = (resultRes.data || [])[0] || null;
		await nextTick();
		if (phaseMetrics.value.length) renderCharts();
		if (hasAlphas.value && heatView.value !== 'cell') renderHeatmap();
		if (!isActive.value) {
			emit('refresh');
			stop();
		}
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

const open = async (row: any) => {
	task.value = row;
	metrics.value = [];
	result.value = null;
	// 默认展示任务当前阶段的曲线(重训中的任务直接看重训曲线)
	activePhase.value = row.current_phase === 'retrain' ? 'retrain' : 'search';
	heatCell.value = 'normal';
	heatView.value = 'cell';
	cellEpoch.value = 1;
	visible.value = true;
	stop();
	await poll();
	if (isActive.value) timer = setInterval(poll, 3000);
};

onBeforeUnmount(() => {
	stop();
	lossChart?.dispose();
	accChart?.dispose();
	heatChart?.dispose();
});

defineExpose({ open });
</script>

<style scoped>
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
.arch-hint {
	margin: 0 0 10px;
	color: #606266;
	font-size: 13px;
	line-height: 1.6;
}
.arch-alert {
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
