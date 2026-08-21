<template>
	<el-drawer v-model="visible" title="任务详情" size="55%">
		<template v-if="task">
			<el-descriptions :column="2" border>
				<el-descriptions-item label="任务名称">{{ task.task_name }}</el-descriptions-item>
				<el-descriptions-item label="状态">
					<el-tag :type="statusTagType(task.status)">{{ task.status_label }}</el-tag>
				</el-descriptions-item>
				<el-descriptions-item label="算法">{{ task.algorithm_name }}</el-descriptions-item>
				<el-descriptions-item label="数据集">{{ task.dataset_name }}</el-descriptions-item>
				<el-descriptions-item label="轮次">{{ task.current_epoch }} / {{ task.total_epochs }}</el-descriptions-item>
				<el-descriptions-item label="创建人">{{ task.creator_name }}</el-descriptions-item>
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
			<el-empty v-if="!metrics.length" description="暂无训练指标" :image-size="60" />
			<template v-else>
				<div ref="lossChartRef" style="height: 260px"></div>
				<div ref="accChartRef" style="height: 260px"></div>
			</template>

			<el-divider content-position="left">搜索结果</el-divider>
			<el-empty v-if="!result" description="暂无结果(任务完成后生成)" :image-size="60" />
			<el-descriptions v-else :column="2" border>
				<el-descriptions-item label="最优准确率">{{ result.best_acc }}%</el-descriptions-item>
				<el-descriptions-item label="最优轮次">{{ result.best_epoch }}</el-descriptions-item>
				<el-descriptions-item label="参数量(M)">{{ result.params_m ?? '-' }}</el-descriptions-item>
				<el-descriptions-item label="计算量(MFLOPs)">{{ result.flops_m ?? '-' }}</el-descriptions-item>
				<el-descriptions-item label="架构(genotype)" :span="2">
					<div style="font-family: monospace; white-space: pre-wrap; word-break: break-all">{{ result.genotype_text }}</div>
				</el-descriptions-item>
			</el-descriptions>
		</template>
	</el-drawer>
</template>

<script lang="ts" setup>
import { ref, nextTick } from 'vue';
import * as echarts from 'echarts';
import { GetMetrics, GetResult } from './api';

const visible = ref(false);
const task = ref<any>(null);
const metrics = ref<any[]>([]);
const result = ref<any>(null);
const lossChartRef = ref();
const accChartRef = ref();

const statusTagType = (status: string) => {
	const map: Record<string, string> = { pending: 'info', running: 'primary', success: 'success', failed: 'danger', cancelled: 'warning' };
	return map[status] || 'info';
};

const renderCharts = () => {
	const epochs = metrics.value.map((m) => m.epoch);
	const lossChart = echarts.init(lossChartRef.value);
	lossChart.setOption({
		title: { text: '损失曲线', textStyle: { fontSize: 14 } },
		tooltip: { trigger: 'axis' },
		legend: { data: ['训练损失', '验证损失'] },
		grid: { left: 50, right: 20, top: 50, bottom: 30 },
		xAxis: { type: 'category', name: 'epoch', data: epochs },
		yAxis: { type: 'value', name: 'loss' },
		series: [
			{ name: '训练损失', type: 'line', smooth: true, data: metrics.value.map((m) => m.train_loss) },
			{ name: '验证损失', type: 'line', smooth: true, data: metrics.value.map((m) => m.val_loss) },
		],
	});
	const accChart = echarts.init(accChartRef.value);
	accChart.setOption({
		title: { text: '准确率曲线', textStyle: { fontSize: 14 } },
		tooltip: { trigger: 'axis' },
		legend: { data: ['训练准确率', '验证准确率'] },
		grid: { left: 50, right: 20, top: 50, bottom: 30 },
		xAxis: { type: 'category', name: 'epoch', data: epochs },
		yAxis: { type: 'value', name: 'acc(%)' },
		series: [
			{ name: '训练准确率', type: 'line', smooth: true, data: metrics.value.map((m) => m.train_acc) },
			{ name: '验证准确率', type: 'line', smooth: true, data: metrics.value.map((m) => m.val_acc) },
		],
	});
};

const open = async (row: any) => {
	task.value = row;
	metrics.value = [];
	result.value = null;
	visible.value = true;
	const [metricRes, resultRes]: any = await Promise.all([GetMetrics(row.id), GetResult(row.id)]);
	metrics.value = metricRes.data || [];
	result.value = (resultRes.data || [])[0] || null;
	if (metrics.value.length) {
		await nextTick();
		renderCharts();
	}
};

defineExpose({ open });
</script>
