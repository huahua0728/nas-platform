<template>
	<fs-page>
		<el-card shadow="never" style="margin-bottom: 10px">
			<el-button type="primary" @click="openCreate">创建NAS任务</el-button>
			<el-button type="success" @click="openCompare()">结果对比</el-button>
			<el-button @click="crudExpose.doRefresh()">刷新</el-button>
			<span v-if="autoRefreshing" class="auto-refresh-hint">有任务运行中, 列表自动刷新…</span>
		</el-card>
		<fs-crud ref="crudRef" v-bind="crudBinding"></fs-crud>
		<CreateTask ref="createTaskRef" @success="crudExpose.doRefresh()" />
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
import Detail from './Detail.vue';
import LogViewer from './LogViewer.vue';
import Compare from './Compare.vue';

const createTaskRef = ref();
const detailRef = ref();
const logViewerRef = ref();
const compareRef = ref();

const openCreate = () => createTaskRef.value.open();
const openDetail = (row: any) => detailRef.value.open(row);
const openLog = (row: any) => logViewerRef.value.open(row);
const openCompare = (ids?: number[]) => compareRef.value.open(ids);

const { crudBinding, crudRef, crudExpose } = useFs({ createCrudOptions, context: { openDetail, openLog, openCompare } });

// 列表自动刷新: 存在活动任务(排队/运行中)时每4秒刷新一次进度, 无活动任务则停止
const autoRefreshing = ref(false);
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
.auto-refresh-hint {
	margin-left: 12px;
	color: #67c23a;
	font-size: 12px;
}
</style>
