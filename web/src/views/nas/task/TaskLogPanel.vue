<template>
	<div class="task-log-panel">
		<div class="log-toolbar">
			<el-tag v-if="task" :type="taskStatusTagType(task.status)" size="small">
				{{ taskStatusLabel(task.status) }}
			</el-tag>
			<el-checkbox v-model="autoScroll">自动滚动</el-checkbox>
			<el-button size="small" :loading="downloading" :disabled="!task" @click="downloadLog">下载完整日志</el-button>
			<span class="log-hint">{{ finished ? '任务已结束' : '实时刷新中…' }}</span>
		</div>
		<div ref="logBoxRef" class="log-box" :style="boxStyle" @scroll="onScroll">
			<pre v-if="content">{{ content }}<span v-if="!finished" class="log-cursor">▌</span></pre>
			<el-empty v-else-if="finished" description="暂无日志" :image-size="60" />
			<div v-else class="log-loading">加载日志中…</div>
		</div>
	</div>
</template>

<script lang="ts" setup>
import { ref, computed, nextTick, onBeforeUnmount, watch } from 'vue';
import { ElMessage } from 'element-plus';
import { DownloadTaskLog, GetLogs } from './api';
import { taskStatusLabel, taskStatusTagType } from '../shared/statusStyle';
import { ensureTaskNotifyPermission, notifyTaskFinishedIfNeeded } from '../shared/taskNotify';
import type { NasTask } from './types';

const props = withDefaults(
	defineProps<{
		task: NasTask | null;
		height?: string;
		autoStart?: boolean;
	}>(),
	{
		height: 'calc(100vh - 240px)',
		autoStart: true,
	},
);

const content = ref('');
const offset = ref(0);
const finished = ref(false);
const autoScroll = ref(true);
const logBoxRef = ref<HTMLElement>();
const downloading = ref(false);
let timer: ReturnType<typeof setInterval> | null = null;
let pollPreviousStatus: string | null = null;

const boxStyle = computed(() => ({ height: props.height }));

const downloadLog = async () => {
	if (!props.task) return;
	downloading.value = true;
	try {
		const res: any = await DownloadTaskLog(props.task.id);
		const blob: Blob = res.data instanceof Blob ? res.data : new Blob([res.data], { type: 'text/plain' });
		const elink = document.createElement('a');
		elink.href = URL.createObjectURL(blob);
		elink.download = `NAS-task-${props.task.id}.log`;
		elink.click();
		URL.revokeObjectURL(elink.href);
	} catch (e) {
		ElMessage.error('日志下载失败');
	} finally {
		downloading.value = false;
	}
};

const scrollBottom = () => {
	if (!autoScroll.value || !logBoxRef.value) return;
	logBoxRef.value.scrollTop = logBoxRef.value.scrollHeight;
};

const onScroll = () => {
	const el = logBoxRef.value;
	if (!el) return;
	autoScroll.value = el.scrollHeight - el.scrollTop - el.clientHeight < 30;
};

const poll = async () => {
	if (!props.task) return;
	const previousStatus = pollPreviousStatus ?? props.task.status;
	try {
		const res: any = await GetLogs(props.task.id, offset.value);
		const d = res.data || {};
		if (d.content) {
			content.value += d.content;
			offset.value = d.offset;
			await nextTick();
			scrollBottom();
		}
		finished.value = !!d.finished;
		if (finished.value) {
			notifyTaskFinishedIfNeeded(props.task, previousStatus);
			stop();
		}
		pollPreviousStatus = props.task?.status ?? null;
	} catch (e) {
		// 单次轮询失败不中断
	}
};

const stop = () => {
	if (timer) {
		clearInterval(timer);
		timer = null;
	}
};

const start = (row: NasTask) => {
	stop();
	content.value = '';
	offset.value = 0;
	finished.value = false;
	autoScroll.value = true;
	pollPreviousStatus = row.status;
	if (['pending', 'running'].includes(row.status)) {
		ensureTaskNotifyPermission();
	}
	poll();
	if (!finished.value) timer = setInterval(poll, 2000);
};

watch(
	() => props.task?.id,
	(id) => {
		if (!props.autoStart || !id || !props.task) {
			stop();
			return;
		}
		start(props.task);
	},
	{ immediate: true },
);

onBeforeUnmount(stop);

defineExpose({ start, stop });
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
	overflow-y: auto;
	background: #1e1e1e;
	border-radius: 8px;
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
