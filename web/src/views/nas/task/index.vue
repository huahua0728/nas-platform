<template>
	<fs-page>
		<el-alert
			v-if="statusHint"
			:title="statusHint"
			:type="statusLevel"
			show-icon
			:closable="false"
			class="worker-alert"
		/>
		<el-collapse v-if="healthInfo" class="health-panel">
			<el-collapse-item title="平台健康检查" name="health">
				<div class="health-grid">
					<span>Redis: {{ healthInfo.redis ? '已连接' : '未连接' }}</span>
					<span>Worker: {{ healthInfo.worker_online ? '在线' : '离线' }}</span>
					<span>PyTorch: {{ healthInfo.pytorch?.installed ? healthInfo.pytorch.version : '未安装' }}</span>
					<span v-if="healthInfo.pytorch?.device_type">设备: {{ healthInfo.pytorch.device_type }}</span>
					<span v-if="healthInfo.pytorch?.gpu">GPU: {{ healthInfo.pytorch.gpu }}</span>
					<span v-if="healthInfo.pytorch?.gpu_memory_free_gb != null">
						显存: {{ healthInfo.pytorch.gpu_memory_free_gb }}/{{ healthInfo.pytorch.gpu_memory_total_gb }} GB
					</span>
					<span v-if="healthInfo.disk_free_gb != null">磁盘剩余: {{ healthInfo.disk_free_gb }} GB</span>
					<span v-if="healthInfo.gpu_worker_cmd" class="health-cmd">GPU Worker: {{ healthInfo.gpu_worker_cmd }}</span>
				</div>
			</el-collapse-item>
		</el-collapse>
		<fs-crud ref="crudRef" v-bind="crudBinding"></fs-crud>
		<CreateTask ref="createTaskRef" @success="onCreateSuccess" />
		<RetrainDialog ref="retrainRef" @success="crudExpose.doRefresh()" />
		<Detail ref="detailRef" @refresh="onDetailRefresh" />
		<LogViewer ref="logViewerRef" />
		<Compare ref="compareRef" />
		<ExperimentGroupDialog ref="experimentRef" @success="crudExpose.doRefresh()" />
	</fs-page>
</template>

<script lang="ts" setup name="nasTask">
import { onMounted, onBeforeUnmount, ref } from 'vue';
import { useFs } from '@fast-crud/fast-crud';
import { createCrudOptions } from './crud';
import { GetActiveCount, GetPlatformHealth, GetWorkerStatus } from './api';
import CreateTask from './CreateTask.vue';
import RetrainDialog from './RetrainDialog.vue';
import Detail from './Detail.vue';
import LogViewer from './LogViewer.vue';
import Compare from './Compare.vue';
import ExperimentGroupDialog from './ExperimentGroupDialog.vue';

const createTaskRef = ref();
const retrainRef = ref();
const detailRef = ref();
const logViewerRef = ref();
const compareRef = ref();
const experimentRef = ref();
const openCreate = () => createTaskRef.value.open();
const openRetrain = (row: any) => retrainRef.value.open(row);
const openDetail = (row: any) => {
	if (!detailRef.value?.open) {
		console.error('Detail 组件未就绪');
		return;
	}
	detailRef.value.open(row);
};
const openLog = (row: any) => logViewerRef.value.open(row);
const openCompare = (ids?: number[]) => compareRef.value.open(ids);
const openExperiment = () => experimentRef.value?.open();
const onDetailRefresh = () => {
	crudExpose.doRefresh();
	checkAndRefresh();
};

const onCreateSuccess = () => {
	crudExpose.doRefresh();
	checkAndRefresh();
};

// 列表自动刷新: 存在活动任务(排队/运行中)时每4秒刷新一次进度, 无活动任务则停止
const autoRefreshing = ref(false);
const statusHint = ref('');
const statusLevel = ref<'success' | 'warning' | 'info'>('info');
const healthInfo = ref<any>(null);

const { crudBinding, crudRef, crudExpose } = useFs({
	createCrudOptions,
	context: {
		openCreate,
		openRetrain,
		openDetail,
		openLog,
		openCompare,
		openExperiment,
		autoRefreshing,
	},
});

const buildStatusHint = (ws: any) => {
	const running = ws.running || 0;
	const pending = ws.pending || 0;
	// solo Worker 训练时 ping 会失败, 后端可能误报离线; 有运行中任务则以训练心跳为准
	if (ws.level === 'warning' && running > 0) {
		statusLevel.value = 'success';
		statusHint.value = `Worker 在线, ${running} 个任务训练中。`;
		return;
	}
	if (ws.hint) {
		statusLevel.value = ws.level || 'info';
		statusHint.value = ws.hint;
		return;
	}
	if (running > 0) {
		statusLevel.value = 'success';
		statusHint.value = `Worker 在线, ${running} 个任务训练中。`;
		return;
	}
	if (autoRefreshing.value || pending > 0) {
		statusLevel.value = 'success';
		statusHint.value = `Worker 在线。排队 ${pending} 个, 列表自动刷新。`;
		return;
	}
	statusLevel.value = 'success';
	statusHint.value = 'Worker 在线, 当前没有排队任务。';
};

let refreshTimer: any = null;
let wasActive = false;
const checkAndRefresh = async () => {
	try {
		const [activeRes, workerRes, healthRes]: any = await Promise.all([
			GetActiveCount(),
			GetWorkerStatus(),
			GetPlatformHealth(),
		]);
		healthInfo.value = healthRes.data || null;
		const hasActive = (activeRes.data?.count || 0) > 0;
		autoRefreshing.value = hasActive;
		buildStatusHint(workerRes.data || {});
		// 刚从运行中变为结束时再刷一次, 否则会停在「运行中 15/15」
		if (hasActive || wasActive) crudExpose.doRefresh();
		wasActive = hasActive;
	} catch (e) {
		// 单次查询失败忽略, 下个周期继续
	}
};

onMounted(() => {
	crudExpose.doRefresh();
	checkAndRefresh();
	refreshTimer = setInterval(checkAndRefresh, 4000);
});

onBeforeUnmount(() => {
	if (refreshTimer) {
		clearInterval(refreshTimer);
		refreshTimer = null;
	}
});
</script>

<style scoped>
/* 动作栏自动刷新提示文字样式 */
.worker-alert {
	margin: 8px 12px 0;
}
.health-panel {
	margin: 0 12px 8px;
}
.health-grid {
	display: flex;
	flex-wrap: wrap;
	gap: 16px;
	font-size: 13px;
	color: #606266;
}
.health-cmd {
	flex: 1 1 100%;
	font-size: 12px;
	color: #909399;
	word-break: break-all;
}
</style>
