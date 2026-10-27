<template>
	<div class="nas-resource-bar">
		<div class="nas-resource-item">
			<span class="nas-resource-dot" :class="workerDotClass" />
			<span>Worker: {{ workerOnline ? '在线' : '离线' }}</span>
		</div>
		<div v-if="health?.redis != null" class="nas-resource-item">
			<span class="nas-resource-dot" :class="health.redis ? '' : 'nas-resource-dot--offline'" />
			<span>Redis: {{ health.redis ? '已连接' : '未连接' }}</span>
		</div>
		<div v-if="health?.pytorch" class="nas-resource-item">
			<span>PyTorch {{ health.pytorch.installed ? health.pytorch.version : '未安装' }}</span>
		</div>
		<div v-if="health?.pytorch?.device_type" class="nas-resource-item">
			<span>设备: {{ health.pytorch.device_type }}</span>
		</div>
		<div v-if="health?.pytorch?.gpu" class="nas-resource-item">
			<span>GPU: {{ health.pytorch.gpu }}</span>
		</div>
		<div v-if="health?.pytorch?.gpu_memory_free_gb != null" class="nas-resource-item">
			<span>
				显存: {{ health.pytorch.gpu_memory_free_gb }}/{{ health.pytorch.gpu_memory_total_gb }} GB
			</span>
		</div>
		<div v-if="health?.disk_free_gb != null" class="nas-resource-item">
			<span>磁盘剩余: {{ health.disk_free_gb }} GB</span>
		</div>
		<div v-if="statusHint" class="nas-resource-item" style="margin-left: auto">
			<el-tag :type="statusLevel" size="small" effect="plain">{{ statusHint }}</el-tag>
		</div>
	</div>
</template>

<script lang="ts" setup>
import { computed } from 'vue';

const props = defineProps<{
	health?: Record<string, any> | null;
	worker?: Record<string, any> | null;
	statusHint?: string;
	statusLevel?: 'success' | 'warning' | 'info' | 'danger';
}>();

const workerOnline = computed(() => {
	const ws = props.worker || {};
	if (ws.level === 'warning' && (ws.running || 0) > 0) return true;
	return !!ws.worker_online;
});

const workerDotClass = computed(() => {
	if (workerOnline.value) return '';
	return props.worker?.level === 'warning' ? 'nas-resource-dot--warn' : 'nas-resource-dot--offline';
});
</script>

<style scoped lang="scss">
@import './nasTheme.scss';
</style>
