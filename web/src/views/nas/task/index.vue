<template>
	<fs-page>
		<fs-crud ref="crudRef" v-bind="crudBinding"></fs-crud>
		<CreateTask ref="createTaskRef" @success="crudExpose.doRefresh()" />
		<RetrainDialog ref="retrainRef" @success="crudExpose.doRefresh()" />
		<Detail ref="detailRef" />
		<LogViewer ref="logViewerRef" />
		<Compare ref="compareRef" />
	</fs-page>
</template>

<script lang="ts" setup name="nasTask">
import { onMounted, onBeforeUnmount, ref } from 'vue';
import { useFs } from '@fast-crud/fast-crud';
import { createCrudOptions } from './crud';
import { GetActiveCount } from './api';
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

// 列表自动刷新: 存在活动任务(排队/运行中)时每4秒刷新一次进度, 无活动任务则停止
const autoRefreshing = ref(false);

const { crudBinding, crudRef, crudExpose } = useFs({
	createCrudOptions,
	context: { openCreate, openRetrain, openDetail, openLog, openCompare, autoRefreshing },
});

let refreshTimer: any = null;
const checkAndRefresh = async () => {
	try {
		const res: any = await GetActiveCount();
		const hasActive = (res.data?.count || 0) > 0;
		autoRefreshing.value = hasActive;
		if (hasActive) crudExpose.doRefresh();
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
:deep(.auto-refresh-hint) {
	color: #67c23a !important;
	font-size: 12px;
}
</style>
