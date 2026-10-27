<template>
	<el-drawer
		v-model="visible"
		:title="`训练日志 - ${task?.task_name || ''}`"
		size="55%"
		:close-on-click-modal="false"
		@close="onClose"
	>
		<TaskLogPanel v-if="task" ref="panelRef" :task="task" />
	</el-drawer>
</template>

<script lang="ts" setup>
import { ref } from 'vue';
import TaskLogPanel from './TaskLogPanel.vue';
import type { NasTask } from './types';

const emit = defineEmits<{ (e: 'closed'): void }>();

const visible = ref(false);
const task = ref<NasTask | null>(null);
const panelRef = ref<InstanceType<typeof TaskLogPanel>>();

const onClose = () => {
	panelRef.value?.stop();
	emit('closed');
};

const open = (row: NasTask) => {
	task.value = row;
	visible.value = true;
};

defineExpose({ open });
</script>
