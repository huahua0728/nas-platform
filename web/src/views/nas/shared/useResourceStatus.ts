import { onBeforeUnmount, onMounted, ref } from 'vue';
import { GetPlatformHealth, GetWorkerStatus } from '../task/api';

export function useResourceStatus(options?: { pollInterval?: number; loadOnMount?: boolean }) {
	const pollInterval = options?.pollInterval ?? 8000;
	const loadOnMount = options?.loadOnMount !== false;

	const healthInfo = ref<Record<string, any> | null>(null);
	const workerStatus = ref<Record<string, any> | null>(null);
	const statusHint = ref('');
	const statusLevel = ref<'success' | 'warning' | 'info' | 'danger'>('info');

	const buildStatusHint = (ws: Record<string, any>) => {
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
		statusLevel.value = workerOnline(ws) ? 'success' : 'warning';
		statusHint.value = workerOnline(ws) ? 'Worker 在线, 当前没有排队任务' : 'Worker 离线';
	};

	const workerOnline = (ws: Record<string, any>) => {
		if (ws.level === 'warning' && (ws.running || 0) > 0) return true;
		return !!ws.worker_online;
	};

	const refresh = async () => {
		try {
			const [workerRes, healthRes]: any = await Promise.all([GetWorkerStatus(), GetPlatformHealth()]);
			healthInfo.value = healthRes.data || null;
			workerStatus.value = workerRes.data || {};
			buildStatusHint(workerRes.data || {});
		} catch {
			// 单次查询失败忽略
		}
	};

	let timer: ReturnType<typeof setInterval> | null = null;

	onMounted(async () => {
		if (loadOnMount) await refresh();
		if (pollInterval > 0) {
			timer = setInterval(refresh, pollInterval);
		}
	});

	onBeforeUnmount(() => {
		if (timer) {
			clearInterval(timer);
			timer = null;
		}
	});

	return {
		healthInfo,
		workerStatus,
		statusHint,
		statusLevel,
		refresh,
	};
}
