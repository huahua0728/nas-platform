<template>
	<el-drawer v-model="visible" title="任务详情" size="55%" @close="stop">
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
				<el-descriptions-item label="轮次">{{ task.current_epoch }} / {{ task.total_epochs }}</el-descriptions-item>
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

			<!-- 架构演化热力图: 展示搜索过程中各算子权重如何收敛(仅新任务记录alpha快照) -->
			<template v-if="hasAlphas">
				<el-divider content-position="left">架构演化热力图</el-divider>
				<div style="display: flex; gap: 12px; align-items: center; margin-bottom: 12px; flex-wrap: wrap">
					<el-radio-group v-model="heatCell" size="small">
						<el-radio-button value="normal">normal细胞</el-radio-button>
						<el-radio-button value="reduce">reduce细胞</el-radio-button>
					</el-radio-group>
					<el-radio-group v-model="heatView" size="small">
						<el-radio-button value="op">算子权重演化</el-radio-button>
						<el-radio-button value="edge">边级演化</el-radio-button>
					</el-radio-group>
					<span style="color: #909399; font-size: 12px">{{ heatViewHint }}</span>
				</div>
				<div ref="heatChartRef" style="height: 340px"></div>
			</template>

			<el-divider content-position="left">搜索结果</el-divider>
			<el-empty v-if="!result" description="暂无结果(任务完成后生成)" :image-size="60" />
			<el-descriptions v-else :column="2" border>
				<el-descriptions-item label="搜索最优准确率">{{ result.best_acc }}%</el-descriptions-item>
				<el-descriptions-item label="搜索最优轮次">{{ result.best_epoch }}</el-descriptions-item>
				<el-descriptions-item label="重训最优准确率">
					<template v-if="result.eval_best_acc != null">{{ result.eval_best_acc }}%</template>
					<span v-else style="color: #909399">未重训</span>
				</el-descriptions-item>
				<el-descriptions-item label="重训最优轮次">{{ result.eval_best_epoch ?? '-' }}</el-descriptions-item>
				<el-descriptions-item label="参数量(M)">{{ result.params_m ?? '-' }}</el-descriptions-item>
				<el-descriptions-item label="计算量(MFLOPs)">{{ result.flops_m ?? '-' }}</el-descriptions-item>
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
import { GetObj, GetMetrics, GetResult, RenderArch } from './api';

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
const heatView = ref<'op' | 'edge'>('op');

// 含alpha快照的搜索期指标(每轮一份softmax概率矩阵)
const alphaMetrics = computed(() =>
	metrics.value.filter((m: any) => (m.phase || 'search') === 'search' && m.extra?.alphas?.normal)
);
const hasAlphas = computed(() => alphaMetrics.value.length > 0);
const heatViewHint = computed(() =>
	heatView.value === 'op' ? '每条边对各算子的平均概率, 观察哪类算子逐渐占优' : '每条边每轮的胜出算子, 观察架构如何收敛'
);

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
	const ms = alphaMetrics.value;
	const epochs = ms.map((m: any) => m.epoch);
	const ops: string[] = ms[0].extra.alphas.ops;
	const data: number[][] = [];
	let yData: string[];
	let visualMap: any;
	if (heatView.value === 'op') {
		// 算子权重演化: 每轮每个算子在全部边上的平均概率
		yData = ops;
		ms.forEach((m: any, xi: number) => {
			const matrix: number[][] = m.extra.alphas[heatCell.value] || [];
			ops.forEach((_op: string, yi: number) => {
				const avg = matrix.reduce((s, row) => s + (row[yi] || 0), 0) / (matrix.length || 1);
				data.push([xi, yi, Number(avg.toFixed(4))]);
			});
		});
		visualMap = {
			min: 0,
			// 平均概率通常远低于1, 色阶上限取数据最大值以拉开对比
			max: Math.max(0.2, ...data.map((d) => d[2])),
			calculable: true,
			orient: 'horizontal',
			left: 'center',
			bottom: 0,
			text: ['高', '低'],
			inRange: { color: ['#ebeef5', '#a0cfff', '#409eff', '#1d4ed8'] },
		};
	} else {
		// 边级演化: 每轮每条边的胜出算子(argmax), 离散着色
		yData = edgeLabels;
		ms.forEach((m: any, xi: number) => {
			const matrix: number[][] = m.extra.alphas[heatCell.value] || [];
			matrix.forEach((row, yi) => {
				data.push([xi, yi, row.indexOf(Math.max(...row))]);
			});
		});
		visualMap = {
			type: 'piecewise',
			pieces: ops.map((op, i) => ({ value: i, label: op, color: OP_COLORS[i] })),
			orient: 'horizontal',
			left: 'center',
			bottom: 0,
		};
	}
	heatChart.setOption(
		{
			title: {
				text: `${heatCell.value}细胞 · ${heatView.value === 'op' ? '算子权重演化' : '边级演化'}`,
				textStyle: { fontSize: 14 },
			},
			tooltip: {
				position: 'top',
				formatter: (p: any) => {
					const [xi, yi, v] = p.value;
					if (heatView.value === 'op') return `epoch ${epochs[xi]}<br/>${ops[yi]}: ${(v * 100).toFixed(1)}%`;
					return `epoch ${epochs[xi]}<br/>边 ${edgeLabels[yi]} → ${ops[v]}`;
				},
			},
			grid: { left: 70, right: 20, top: 50, bottom: heatView.value === 'op' ? 70 : 90 },
			xAxis: { type: 'category', name: 'epoch', data: epochs, splitArea: { show: true } },
			yAxis: { type: 'category', data: yData, splitArea: { show: true } },
			visualMap,
			series: [{ type: 'heatmap', data, emphasis: { itemStyle: { borderColor: '#333', borderWidth: 1 } } }],
		},
		{ notMerge: true }
	);
};

watch([heatCell, heatView], async () => {
	await nextTick();
	renderHeatmap();
});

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
		if (hasAlphas.value) renderHeatmap();
		if (!isActive.value) stop();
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
	heatView.value = 'op';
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
</style>
