/** 任务双阶段进度与 ETA 计算 */

import { isActiveTaskStatus } from './statusStyle';
import { getTaskCapabilities, supportsPhase } from '../task/capabilities';
import type { NasTask } from '../task/types';

export type PhaseStepState = 'pending' | 'active' | 'done' | 'failed' | 'skipped';

export function formatDuration(seconds: number | null | undefined): string {
	if (seconds == null || !Number.isFinite(seconds) || seconds < 0) return '-';
	const s = Math.round(seconds);
	if (s < 60) return `${s}秒`;
	if (s < 3600) {
		const m = Math.floor(s / 60);
		const r = s % 60;
		return r > 0 ? `${m}分${r}秒` : `${m}分`;
	}
	const h = Math.floor(s / 3600);
	const m = Math.floor((s % 3600) / 60);
	return m > 0 ? `${h}小时${m}分` : `${h}小时`;
}

export function elapsedSeconds(task: NasTask | null | undefined): number | null {
	if (!task) return null;
	const startStr = task.started_time || task.create_datetime;
	if (!startStr) return null;
	const startMs = new Date(startStr).getTime();
	if (!Number.isFinite(startMs)) return null;
	if (task.finished_time && !isActiveTaskStatus(task.status)) {
		const endMs = new Date(task.finished_time).getTime();
		if (Number.isFinite(endMs)) return Math.max(0, (endMs - startMs) / 1000);
	}
	return Math.max(0, (Date.now() - startMs) / 1000);
}

/** 基于总进度线性外推剩余时间 */
export function estimateRemainingSeconds(task: NasTask | null | undefined): number | null {
	if (!task || !isActiveTaskStatus(task.status)) return null;
	const progress = task.progress ?? 0;
	if (progress <= 3 || progress >= 98) return null;
	const elapsed = elapsedSeconds(task);
	if (elapsed == null || elapsed < 30) return null;
	return (elapsed / progress) * (100 - progress);
}

export function phaseEpochProgress(task: NasTask | null | undefined): number {
	if (!task) return 0;
	const current = task.current_epoch ?? 0;
	const total = task.phase_total_epochs || task.total_epochs || 0;
	if (total <= 0) return 0;
	return Math.min(100, Math.round((current / total) * 100));
}

export function showRetrainStep(task: NasTask | null | undefined): boolean {
	if (!task) return false;
	if (task.current_phase === 'retrain') return true;
	if (task.eval_acc != null) return true;
	return supportsPhase(getTaskCapabilities(task), 'retrain');
}

export function getSearchStepState(task: NasTask | null | undefined): PhaseStepState {
	if (!task) return 'pending';
	if (task.current_phase === 'retrain') return 'done';
	if (task.status === 'failed') return 'failed';
	if (task.status === 'success') return 'done';
	if (task.status === 'cancelled') {
		return (task.current_epoch ?? 0) > 0 ? 'done' : 'pending';
	}
	if (isActiveTaskStatus(task.status)) return 'active';
	return 'pending';
}

export function getRetrainStepState(task: NasTask | null | undefined): PhaseStepState {
	if (!task || !showRetrainStep(task)) return 'skipped';
	if (task.current_phase !== 'retrain') {
		if (task.eval_acc != null) return 'done';
		if (task.status === 'success' || task.status === 'cancelled') return 'pending';
		if (task.status === 'failed' && task.current_phase === 'search') return 'skipped';
		return 'pending';
	}
	if (task.status === 'failed') return 'failed';
	if (task.status === 'success') return 'done';
	if (isActiveTaskStatus(task.status)) return 'active';
	return 'pending';
}

export function currentPhaseLabel(task: NasTask | null | undefined): string {
	if (!task) return '-';
	return task.current_phase === 'retrain' ? '重训评估' : '架构搜索';
}

export function phaseProgressText(task: NasTask | null | undefined): string {
	if (!task) return '';
	const current = task.current_epoch ?? 0;
	const total = task.phase_total_epochs || task.total_epochs || 0;
	const unit = task.current_phase === 'retrain' ? '轮' : total > 100 ? '步' : '轮';
	if (total <= 0) return currentPhaseLabel(task);
	return `${currentPhaseLabel(task)} ${current}/${total} ${unit}`;
}
