import { onBeforeUnmount, ref } from 'vue';
import { Session } from '/@/utils/storage';
import { getBaseURL } from '/@/utils/baseUrl';
import type { NasTask } from '../task/types';

export type NasTaskStreamScope = 'list' | 'dashboard' | 'detail';

export type NasTaskStreamPayload = {
	type: 'update';
	scope: NasTaskStreamScope;
	active_count: number;
	active_ids: number[];
	tasks: Partial<NasTask>[];
	stats: { running: number; pending: number };
	dashboard?: {
		stats: Record<string, number | null>;
		active_tasks: NasTask[];
	};
};

export type UseNasTaskStreamOptions = {
	scope?: NasTaskStreamScope;
	taskIds?: number[];
	onUpdate: (payload: NasTaskStreamPayload) => void;
	onError?: (err: Event) => void;
	onClose?: () => void;
	enabled?: () => boolean;
};

function resolveNasTaskStreamBase(): string {
	const envBase = String(import.meta.env.VITE_API_URL || '');
	if (envBase.startsWith('http')) {
		return `${envBase.replace(/\/$/, '')}/api/nas/task/stream/`;
	}
	return `${envBase.replace(/\/$/, '')}/nas/task/stream/`;
}

export function buildNasTaskStreamUrl(options?: { scope?: NasTaskStreamScope; taskIds?: number[] }) {
	const token = Session.get('token') || '';
	const params = new URLSearchParams();
	if (token) params.set('token', token);
	if (options?.scope) params.set('scope', options.scope);
	if (options?.taskIds?.length) params.set('task_ids', options.taskIds.join(','));
	const qs = params.toString();
	const base = resolveNasTaskStreamBase();
	if (base.startsWith('http')) {
		return `${base}${qs ? `?${qs}` : ''}`;
	}
	return `${getBaseURL()}${base.replace(/^\//, '')}${qs ? `?${qs}` : ''}`;
}

/** NAS 任务 SSE 订阅; 连接失败时由调用方回退轮询 */
export function useNasTaskStream(options: UseNasTaskStreamOptions) {
	const connected = ref(false);
	let eventSource: EventSource | null = null;
	let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
	let stopped = false;

	const clearReconnect = () => {
		if (reconnectTimer) {
			clearTimeout(reconnectTimer);
			reconnectTimer = null;
		}
	};

	const close = () => {
		clearReconnect();
		if (eventSource) {
			eventSource.close();
			eventSource = null;
		}
		connected.value = false;
	};

	const scheduleReconnect = () => {
		if (stopped) return;
		clearReconnect();
		reconnectTimer = setTimeout(() => {
			connect();
		}, 5000);
	};

	const connect = () => {
		if (stopped || (options.enabled && !options.enabled())) return;
		close();
		try {
			eventSource = new EventSource(
				buildNasTaskStreamUrl({
					scope: options.scope,
					taskIds: options.taskIds,
				}),
			);
		} catch {
			scheduleReconnect();
			return;
		}

		eventSource.onopen = () => {
			connected.value = true;
		};

		eventSource.addEventListener('update', (event) => {
			try {
				const payload = JSON.parse((event as MessageEvent).data) as NasTaskStreamPayload;
				options.onUpdate(payload);
			} catch {
				// 忽略单次解析失败
			}
		});

		eventSource.addEventListener('close', () => {
			close();
			options.onClose?.();
			scheduleReconnect();
		});

		eventSource.onerror = (err) => {
			options.onError?.(err);
			close();
			scheduleReconnect();
		};
	};

	const start = () => {
		stopped = false;
		connect();
	};

	const stop = () => {
		stopped = true;
		close();
	};

	onBeforeUnmount(stop);

	return { connected, start, stop, reconnect: connect };
}
