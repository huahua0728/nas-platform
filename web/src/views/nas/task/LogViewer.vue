<template>
	<el-drawer v-model="visible" :title="`训练日志 - ${task?.task_name || ''}`" size="55%" :close-on-click-modal="false" @close="stop">
		<div class="log-toolbar">
			<el-tag v-if="task" :type="statusTagType(task.status)" size="small">{{ statusLabel }}</el-tag>
			<el-checkbox v-model="autoScroll">自动滚动</el-checkbox>
			<span class="log-hint">{{ finished ? '任务已结束' : '实时刷新中…' }}</span>
		</div>
		<div ref="logBoxRef" class="log-box" @scroll="onScroll">
			<pre v-if="content">{{ content }}<span v-if="!finished" class="log-cursor">▌</span></pre>
			<el-empty v-else-if="finished" description="暂无日志" :image-size="60" />
			<div v-else class="log-loading">加载日志中…</div>
		</div>
	</el-drawer>
</template>

<script lang="ts" setup>
import { ref, computed, nextTick, onBeforeUnmount } from 'vue';
import { GetLogs } from './api';
import { statusDict } from './crud';

const visible = ref(false);
const task = ref<any>(null);
const content = ref('');
const offset = ref(0);
const finished = ref(false);
const autoScroll = ref(true);
const logBoxRef = ref();
let timer: any = null;

const statusLabel = computed(() => statusDict.find((d) => d.value === task.value?.status)?.label || task.value?.status || '');
const statusTagType = (status: string) => {
	const map: Record<string, string> = { pending: 'info', running: 'primary', success: 'success', failed: 'danger', cancelled: 'warning' };
	return map[status] || 'info';
};

const scrollBottom = () => {
	if (!autoScroll.value || !logBoxRef.value) return;
	logBoxRef.value.scrollTop = logBoxRef.value.scrollHeight;
};

// 用户滚动: 离开底部则暂停自动滚动, 滚回底部则恢复
const onScroll = () => {
	const el = logBoxRef.value;
	if (!el) return;
	autoScroll.value = el.scrollHeight - el.scrollTop - el.clientHeight < 30;
};

const poll = async () => {
	if (!task.value) return;
	try {
		const res: any = await GetLogs(task.value.id, offset.value);
		const d = res.data || {};
		if (d.content) {
			content.value += d.content;
			offset.value = d.offset;
			await nextTick();
			scrollBottom();
		}
		finished.value = !!d.finished;
		if (d.status) task.value.status = d.status;
		if (finished.value) stop();
	} catch (e) {
		// 单次轮询失败不中断, 下次继续
	}
};

const stop = () => {
	if (timer) {
		clearInterval(timer);
		timer = null;
	}
};

const open = (row: any) => {
	task.value = row;
	content.value = '';
	offset.value = 0;
	finished.value = false;
	autoScroll.value = true;
	visible.value = true;
	stop();
	poll();
	timer = setInterval(poll, 2000);
};

onBeforeUnmount(stop);

defineExpose({ open });
</script>

<style scoped>
.log-toolbar {
	display: flex;
	align-items: center;
	gap: 12px;
	margin-bottom: 10px;
}
.log-hint {
	color: #909399;
	font-size: 12px;
}
.log-box {
	height: calc(100vh - 140px);
	overflow-y: auto;
	background: #1e1e1e;
	border-radius: 6px;
	padding: 12px;
}
.log-box pre {
	margin: 0;
	color: #d4d4d4;
	font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', Menlo, monospace;
	font-size: 12px;
	line-height: 1.6;
	white-space: pre-wrap;
	word-break: break-all;
}
.log-cursor {
	color: #4af626;
	animation: blink 1s step-end infinite;
}
.log-loading {
	color: #909399;
	font-size: 13px;
}
@keyframes blink {
	50% {
		opacity: 0;
	}
}
</style>
