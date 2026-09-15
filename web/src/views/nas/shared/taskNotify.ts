/** NAS 任务完成时浏览器系统通知(需用户授权, 页面不可见时触发) */

export type TaskNotifyPayload = {
	id?: number;
	task_name?: string;
	status?: string;
	current_phase?: string;
};

let permissionRequested = false;

export function isTaskNotifySupported(): boolean {
	return typeof window !== 'undefined' && 'Notification' in window;
}

/** 任务进入运行中时软请求一次通知权限(不阻塞 UI) */
export async function ensureTaskNotifyPermission(): Promise<boolean> {
	if (!isTaskNotifySupported()) return false;
	if (Notification.permission === 'granted') return true;
	if (Notification.permission === 'denied') return false;
	if (permissionRequested) return false;
	permissionRequested = true;
	try {
		const result = await Notification.requestPermission();
		return result === 'granted';
	} catch {
		return false;
	}
}

const TERMINAL_STATUSES = new Set(['success', 'failed', 'cancelled']);
const ACTIVE_STATUSES = new Set(['pending', 'running']);

export function isTerminalTaskStatus(status?: string | null): boolean {
	return !!status && TERMINAL_STATUSES.has(status);
}

export function isActiveTaskStatus(status?: string | null): boolean {
	return !!status && ACTIVE_STATUSES.has(status);
}

/** 从活动态进入终态时通知; 当前标签页可见时不弹窗 */
export function notifyTaskFinishedIfNeeded(
	task: TaskNotifyPayload,
	previousStatus?: string | null,
): void {
	if (!isTaskNotifySupported() || Notification.permission !== 'granted') return;
	if (!task.status || !isTerminalTaskStatus(task.status)) return;
	if (!previousStatus || !isActiveTaskStatus(previousStatus)) return;
	if (document.visibilityState === 'visible') return;

	const phaseLabel = task.current_phase === 'retrain' ? '重训评估' : '架构搜索';
	const name = task.task_name || `任务 #${task.id ?? ''}`;
	const statusText: Record<string, string> = {
		success: '已完成',
		failed: '失败',
		cancelled: '已取消',
	};
	const title = `NAS ${phaseLabel}${statusText[task.status] || task.status}`;
	const body =
		task.status === 'success'
			? `「${name}」训练已结束, 可返回查看结果。`
			: `「${name}」${statusText[task.status] || task.status}, 请查看详情或日志。`;

	try {
		new Notification(title, {
			body,
			tag: task.id != null ? `nas-task-${task.id}` : undefined,
		});
	} catch {
		// 部分环境禁止非用户手势触发的 Notification
	}
}
