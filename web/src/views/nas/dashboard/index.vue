<template>
	<fs-page v-loading="!loaded" class="nas-page">
		<ResourceStatusBar
			:health="healthInfo"
			:worker="workerInfo"
			:status-hint="statusHint"
			:status-level="statusLevel"
		/>

		<el-alert
			v-if="loaded && stats.today_failed > 0"
			class="nas-dashboard-alert"
			type="error"
			:title="`今日有 ${stats.today_failed} 个任务失败`"
			description="可在任务页筛选失败状态查看原因, 或从 quick 档重新提交验证。"
			show-icon
			:closable="false"
		>
			<template #default>
				<el-button link type="primary" @click="goFailedTasks">查看失败任务</el-button>
			</template>
		</el-alert>

		<div v-if="!loaded" class="nas-stat-grid">
			<div v-for="idx in 4" :key="idx" class="nas-stat-card">
				<el-skeleton animated>
					<template #template>
						<el-skeleton-item variant="text" style="width: 40%; margin-bottom: 12px" />
						<el-skeleton-item variant="h1" style="width: 55%" />
					</template>
				</el-skeleton>
			</div>
		</div>
		<div v-else class="nas-stat-grid">
			<div class="nas-stat-card nas-stat-card--primary">
				<div class="nas-stat-card__label">运行中</div>
				<div class="nas-stat-card__value">{{ stats.running }}</div>
			</div>
			<div class="nas-stat-card nas-stat-card--warning">
				<div class="nas-stat-card__label">排队中</div>
				<div class="nas-stat-card__value">{{ stats.pending }}</div>
			</div>
			<div class="nas-stat-card nas-stat-card--success">
				<div class="nas-stat-card__label">今日完成</div>
				<div class="nas-stat-card__value">{{ stats.today_completed }}</div>
			</div>
			<div class="nas-stat-card">
				<div class="nas-stat-card__label">历史成功率</div>
				<div class="nas-stat-card__value">{{ stats.success_rate != null ? `${stats.success_rate}%` : '-' }}</div>
			</div>
		</div>

		<div v-if="loaded && bestTask" class="nas-panel">
			<div class="nas-panel__title">当前最优结果</div>
			<div class="nas-best-task-card">
				<div>
					<div style="font-weight: 600; margin-bottom: 4px">{{ bestTask.task_name }}</div>
					<div style="font-size: 13px; color: var(--el-text-color-secondary)">
						{{ bestTask.algorithm_name }} · {{ bestTask.dataset_name }}
					</div>
				</div>
				<div style="display: flex; gap: 20px; font-size: 13px">
					<div>
						<div style="color: var(--el-text-color-secondary)">重训 acc</div>
						<div style="font-size: 20px; font-weight: 700; color: var(--el-color-success)">
							{{ bestTask.eval_acc != null ? `${bestTask.eval_acc}%` : '未重训' }}
						</div>
					</div>
				<div>
					<div style="color: var(--el-text-color-secondary)">
						{{ isZeroCostTask(bestTask) ? '搜索代理分数' : '搜索 acc' }}
					</div>
					<div style="font-size: 20px; font-weight: 700">
						{{ bestTask.search_acc != null ? `${bestTask.search_acc}${isZeroCostTask(bestTask) ? '' : '%'}` : '-' }}
					</div>
				</div>
				</div>
				<el-button type="primary" link @click="openTaskDetail(bestTask)">查看详情</el-button>
			</div>
		</div>

		<div class="nas-panel">
			<div class="nas-panel__title">快捷操作</div>
			<el-space wrap>
				<el-button type="primary" @click="goTaskPage('create')">创建 NAS 任务</el-button>
				<el-button type="success" @click="goTaskPage('compare')">结果对比</el-button>
				<el-button type="warning" @click="goTaskPage('experiment')">实验组</el-button>
				<el-button @click="router.push('/nasAlgorithm')">算法管理</el-button>
				<el-button @click="router.push('/nasDataset')">数据集管理</el-button>
			</el-space>
		</div>

		<div v-if="loaded && activeTasks.length" class="nas-panel">
			<div class="nas-panel__head">
				<div class="nas-panel__title">进行中任务</div>
				<el-button link type="primary" @click="router.push('/nasTask')">查看全部</el-button>
			</div>
			<div class="nas-active-task-list">
				<div
					v-for="task in activeTasks"
					:key="task.id"
					class="nas-active-task-item"
					@click="openTaskDetail(task)"
				>
					<div class="nas-active-task-item__main">
						<div class="nas-active-task-item__name">{{ task.task_name }}</div>
						<div class="nas-active-task-item__meta">
							{{ task.algorithm_name }} · {{ task.dataset_name }}
						</div>
						<TaskPhaseProgress
							:task="task"
							compact
							:show-steps="false"
							:show-overall-bar="true"
							:show-meta="true"
						/>
					</div>
					<el-tag :type="taskStatusTagType(task.status)" size="small">
						{{ task.status_label || taskStatusLabel(task.status) }}
					</el-tag>
				</div>
			</div>
		</div>

		<div class="nas-panel">
			<div class="nas-panel__head">
				<div class="nas-panel__title">最近任务</div>
				<el-button v-if="recentTasks.length" link type="primary" @click="router.push('/nasTask')">查看全部</el-button>
			</div>
			<EmptyGuide
				v-if="loaded && !stats.total"
				title="欢迎使用 NAS 实验平台"
				description="工作台会汇总任务状态与 GPU 资源。先创建一个 quick 档实验, 跑通后再做 paper 档对比。"
				primary-text="创建 NAS 任务"
				secondary-text="浏览数据集"
				@primary="goTaskPage('create')"
				@secondary="router.push('/nasDataset')"
			/>
			<el-table v-else-if="loaded" :data="recentTasks" stripe style="width: 100%">
				<el-table-column prop="task_name" label="任务名称" min-width="160" show-overflow-tooltip />
				<el-table-column prop="algorithm_name" label="算法" width="120" align="center" />
				<el-table-column prop="dataset_name" label="数据集" width="120" align="center" />
				<el-table-column label="状态" width="100" align="center">
					<template #default="{ row }">
						<el-tag :type="taskStatusTagType(row.status)" size="small">
							{{ row.status_label || taskStatusLabel(row.status) }}
						</el-tag>
					</template>
				</el-table-column>
				<el-table-column label="进度" width="160">
					<template #default="{ row }">
						<el-progress
							:percentage="Math.round(row.progress || 0)"
							:status="row.status === 'success' ? 'success' : row.status === 'failed' ? 'exception' : undefined"
						/>
					</template>
				</el-table-column>
			<el-table-column label="搜索 acc" width="100" align="center">
				<template #default="{ row }">
					{{ row.search_acc != null ? `${row.search_acc}${isZeroCostTask(row) ? '' : '%'}` : '-' }}
					<div v-if="isZeroCostTask(row) && row.search_acc != null" style="font-size: 11px; color: #909399">代理分数</div>
				</template>
			</el-table-column>
				<el-table-column label="重训 acc" width="100" align="center">
					<template #default="{ row }">{{ row.eval_acc != null ? `${row.eval_acc}%` : '未重训' }}</template>
				</el-table-column>
				<el-table-column label="操作" width="90" align="center" fixed="right">
					<template #default="{ row }">
						<el-button type="primary" link size="small" @click="openTaskDetail(row)">详情</el-button>
					</template>
				</el-table-column>
			</el-table>
			<el-skeleton v-else animated :rows="5" style="padding: 8px 0" />
		</div>
	</fs-page>
</template>

<script lang="ts" setup name="nasDashboard">
import { onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue';
import { useRouter } from 'vue-router';
import ResourceStatusBar from '../shared/ResourceStatusBar.vue';
import EmptyGuide from '../shared/EmptyGuide.vue';
import TaskPhaseProgress from '../shared/TaskPhaseProgress.vue';
import { taskStatusLabel, taskStatusTagType } from '../shared/statusStyle';
import { useNasTaskStream } from '../shared/useNasTaskStream';
import { GetDashboardSummary, GetPlatformHealth, GetWorkerStatus } from '../task/api';
import { isZeroCostTask } from '../task/sampleMetrics';
import type { NasTask } from '../task/types';

const router = useRouter();
const stats = reactive({
	total: 0,
	running: 0,
	pending: 0,
	today_completed: 0,
	today_failed: 0,
	success_rate: null as number | null,
});
const recentTasks = ref<NasTask[]>([]);
const activeTasks = ref<NasTask[]>([]);
const bestTask = ref<NasTask | null>(null);
const loaded = ref(false);
const healthInfo = ref<Record<string, any> | null>(null);
const workerInfo = ref<Record<string, any> | null>(null);
const statusHint = ref('');
const statusLevel = ref<'success' | 'warning' | 'info'>('info');

const buildStatusHint = (ws: any) => {
	const running = ws.running || 0;
	const pending = ws.pending || 0;
	if (ws.level === 'warning' && running > 0) {
		statusLevel.value = 'success';
		statusHint.value = `Worker 在线, ${running} 个任务训练中`;
		return;
	}
	if (ws.hint) {
		statusLevel.value = ws.level || 'info';
		statusHint.value = ws.hint;
		return;
	}
	if (running > 0) {
		statusLevel.value = 'success';
		statusHint.value = `Worker 在线, ${running} 个任务训练中`;
		return;
	}
	if (pending > 0) {
		statusLevel.value = 'success';
		statusHint.value = `Worker 在线, 排队 ${pending} 个`;
		return;
	}
	statusLevel.value = 'success';
	statusHint.value = 'Worker 在线, 当前没有排队任务';
};

const loadDashboard = async () => {
	const [dashRes, workerRes, healthRes]: any = await Promise.all([
		GetDashboardSummary(),
		GetWorkerStatus(),
		GetPlatformHealth(),
	]);
	const dash = dashRes.data || {};
	Object.assign(stats, dash.stats || {});
	recentTasks.value = dash.recent_tasks || [];
	activeTasks.value = dash.active_tasks || [];
	bestTask.value = dash.best_task || null;
	loaded.value = true;
	healthInfo.value = healthRes.data || null;
	workerInfo.value = workerRes.data || {};
	buildStatusHint(workerRes.data || {});
};

const openTaskDetail = (row: NasTask) => {
	router.push({
		path: '/nasTask',
		query: { taskId: String(row.id), drawer: 'detail' },
	});
};

const goTaskPage = (action: 'create' | 'compare' | 'experiment') => {
	router.push({ path: '/nasTask', query: { action } });
};

const goFailedTasks = () => {
	router.push({ path: '/nasTask', query: { status: 'failed', view: 'card' } });
};

let refreshTimer: ReturnType<typeof setInterval> | null = null;
const streamActive = ref(false);

const refreshWorkerHealth = async () => {
	const [workerRes, healthRes]: any = await Promise.all([GetWorkerStatus(), GetPlatformHealth()]);
	healthInfo.value = healthRes.data || null;
	workerInfo.value = workerRes.data || {};
	buildStatusHint(workerRes.data || {});
};

const applyDashboardStream = (payload: {
	dashboard?: { stats?: Record<string, number | null>; active_tasks?: NasTask[] };
	stats?: { running: number; pending: number };
}) => {
	if (payload.dashboard?.stats) {
		Object.assign(stats, payload.dashboard.stats);
	}
	if (payload.dashboard?.active_tasks) {
		activeTasks.value = payload.dashboard.active_tasks;
	}
	loaded.value = true;
};

const { start: startDashboardStream, stop: stopDashboardStream, connected: streamConnected } = useNasTaskStream({
	scope: 'dashboard',
	onUpdate: (payload) => {
		streamActive.value = true;
		applyDashboardStream(payload);
	},
	onError: () => {
		streamActive.value = false;
	},
	onClose: () => {
		streamActive.value = false;
	},
});

watch(streamConnected, (value) => {
	streamActive.value = value;
});

const refreshDashboard = async () => {
	if (streamActive.value) {
		await refreshWorkerHealth();
		return;
	}
	await loadDashboard();
};

onMounted(() => {
	startDashboardStream();
	loadDashboard();
	refreshTimer = setInterval(refreshDashboard, 8000);
});

onBeforeUnmount(() => {
	stopDashboardStream();
	if (refreshTimer) clearInterval(refreshTimer);
});
</script>

<style scoped lang="scss">
@import '../shared/nasTheme.scss';

.nas-panel__head {
	display: flex;
	align-items: center;
	justify-content: space-between;
	margin-bottom: 12px;

	.nas-panel__title {
		margin-bottom: 0;
	}
}

.nas-active-task-item {
	grid-template-columns: minmax(0, 1fr) 80px;
	align-items: flex-start;

	&__main {
		min-width: 0;

		:deep(.task-phase-progress) {
			margin-bottom: 0;
			margin-top: 8px;
			padding: 8px 10px;
			background: transparent;
			border: none;
		}
	}
}
</style>
