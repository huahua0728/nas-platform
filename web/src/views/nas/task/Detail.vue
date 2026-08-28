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
	visible.value = true;
	stop();
	await poll();
	if (isActive.value) timer = setInterval(poll, 3000);
};

onBeforeUnmount(() => {
	stop();
	lossChart?.dispose();
	accChart?.dispose();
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
