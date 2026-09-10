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

			<!-- 曲线叠加对比: 按阶段过滤, 避免搜索/重训 epoch 叠在同一条轴上 -->
			<div class="chart-toolbar">
				<span class="hint">曲线阶段</span>
				<el-radio-group v-model="chartPhase" size="small" @change="renderCharts">
					<el-radio-button value="search">架构搜索</el-radio-button>
					<el-radio-button value="retrain">重训评估</el-radio-button>
				</el-radio-group>
			</div>
			<el-divider content-position="left">{{ chartPhaseTitle }} · 验证准确率</el-divider>
			<div ref="accChartRef" style="height: 320px"></div>
			<el-divider content-position="left">{{ chartPhaseTitle }} · 验证损失</el-divider>
			<div ref="lossChartRef" style="height: 320px"></div>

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

const HIGHER_BETTER = new Set(['best_acc', 'eval_best_acc']);

const visible = ref(false);
const loading = ref(false);
const compared = ref(false);
const chartPhase = ref<'search' | 'retrain'>('search');
const taskOptions = ref<any[]>([]);
const selectedIds = ref<number[]>([]);
const rows = ref<any[]>([]);
const accChartRef = ref();
const lossChartRef = ref();
let accChart: any = null;
let lossChart: any = null;

const chartPhaseTitle = computed(() => (chartPhase.value === 'retrain' ? '重训评估(测试集)' : '架构搜索(超网验证)'));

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

const phaseMetrics = (row: any) =>
	(row.metrics || []).filter((m: any) => (m.phase || 'search') === chartPhase.value);

// 拉取单个任务的指标与结果, 组装成一行对比数据
const fetchOne = async (id: number) => {
	const taskInfo: any = taskOptions.value.find((t) => t.id === id) || {};
	const [metricRes, resultRes]: any = await Promise.all([GetMetrics(id), GetResult(id)]);
	return {
		...taskInfo,
		id,
		metrics: metricRes.data || [],
		result: (resultRes.data || [])[0] || null,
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
	} catch (e) {
		ElMessage.error('加载对比数据失败');
	} finally {
		loading.value = false;
	}
};

// 叠加曲线: 每个任务一条线, x轴为epoch数值轴(兼容各任务轮次不同)
const renderCharts = () => {
	if (!accChartRef.value || !lossChartRef.value) return;
	if (!accChart) accChart = echarts.init(accChartRef.value);
	if (!lossChart) lossChart = echarts.init(lossChartRef.value);
	const names = rows.value.map((r) => r.task_name);
	// eslint-disable-next-line no-unused-vars
	const buildOption = (title: string, yName: string, pick: (m: any) => any) => ({
		title: { text: title, textStyle: { fontSize: 14 } },
		tooltip: { trigger: 'axis' },
		legend: { data: names },
		grid: { left: 50, right: 20, top: 50, bottom: 30 },
		xAxis: { type: 'value', name: 'epoch', minInterval: 1 },
		yAxis: { type: 'value', name: yName },
		series: rows.value.map((r) => ({
			name: r.task_name,
			type: 'line',
			smooth: true,
			showSymbol: false,
			data: phaseMetrics(r).map((m: any) => [m.epoch, pick(m)]),
		})),
	});
	accChart.setOption(buildOption(chartPhaseTitle.value + ' · 验证准确率', 'acc(%)', (m) => m.val_acc), { notMerge: true });
	lossChart.setOption(buildOption(chartPhaseTitle.value + ' · 验证损失', 'loss', (m) => m.val_loss), { notMerge: true });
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
</style>
