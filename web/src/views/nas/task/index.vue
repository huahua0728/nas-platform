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
		<fs-crud ref="crudRef" v-bind="crudBinding"></fs-crud>
		<CreateTask ref="createTaskRef" @success="crudExpose.doRefresh()" />
		<RetrainDialog ref="retrainRef" @success="crudExpose.doRefresh()" />
		<Detail ref="detailRef" @refresh="onDetailRefresh" />
		<LogViewer ref="logViewerRef" />
		<Compare ref="compareRef" />
	</fs-page>
</template>

<script lang="ts" setup name="nasTask">
import { onMounted, onBeforeUnmount, ref } from 'vue';
import { useFs } from '@fast-crud/fast-crud';
import { createCrudOptions } from './crud';
import { GetActiveCount, GetWorkerStatus } from './api';
import CreateTask from './CreateTask.vue';
import RetrainDialog from './RetrainDialog.vue';
import Detail from './Detail.vue';
import LogViewer from './LogViewer.vue';
import Compare from './Compare.vue';

const createTaskRef = ref();
const retrainRef = ref();
const detailRef = ref();
const logViewerRef = ref();
const compareRef = ref();

const openCreate = () => createTaskRef.value.open();
const openRetrain = (row: any) => retrainRef.value.open(row);
const openDetail = (row: any) => detailRef.value.open(row);
const openLog = (row: any) => logViewerRef.value.open(row);
const openCompare = (ids?: number[]) => compareRef.value.open(ids);
const onDetailRefresh = () => {
	crudExpose.doRefresh();
	checkAndRefresh();
};

// 列表自动刷新: 存在活动任务(排队/运行中)时每4秒刷新一次进度, 无活动任务则停止
const autoRefreshing = ref(false);
const statusHint = ref('');
const statusLevel = ref<'success' | 'warning' | 'info'>('info');

const { crudBinding, crudRef, crudExpose } = useFs({
	createCrudOptions,
	context: { openCreate, openRetrain, openDetail, openLog, openCompare, autoRefreshing },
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
		const [activeRes, workerRes]: any = await Promise.all([GetActiveCount(), GetWorkerStatus()]);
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
</style>
