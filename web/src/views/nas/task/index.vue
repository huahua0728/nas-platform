<template>
	<fs-page>
		<el-card shadow="never" style="margin-bottom: 10px">
			<el-button type="primary" @click="openCreate">创建NAS任务</el-button>
			<el-button @click="crudExpose.doRefresh()">刷新</el-button>
		</el-card>
		<fs-crud ref="crudRef" v-bind="crudBinding"></fs-crud>
		<CreateTask ref="createTaskRef" @success="crudExpose.doRefresh()" />
		<Detail ref="detailRef" />
	</fs-page>
</template>

<script lang="ts" setup name="nasTask">
import { onMounted, ref } from 'vue';
import { useFs } from '@fast-crud/fast-crud';
import { createCrudOptions } from './crud';
import CreateTask from './CreateTask.vue';
import Detail from './Detail.vue';

const createTaskRef = ref();
const detailRef = ref();

const openCreate = () => createTaskRef.value.open();
const openDetail = (row: any) => detailRef.value.open(row);

const { crudBinding, crudRef, crudExpose } = useFs({ createCrudOptions, context: { openDetail } });

onMounted(() => {
	crudExpose.doRefresh();
});
</script>
