import { GetObj } from './api';
import type { NasTask } from './types';

const ACTIVE_STATUSES = new Set(['pending', 'running']);

/** 列表行需要同步的字段(与 crud columns / rowHandle 对齐) */
export const LIST_ROW_PATCH_KEYS: (keyof NasTask)[] = [
	'status',
	'status_label',
	'current_phase',
	'current_epoch',
	'total_epochs',
	'phase_total_epochs',
	'progress',
	'search_acc',
	'eval_acc',
	'error_msg',
	'error_msg_display',
	'error_log_tail',
	'celery_task_id',
	'has_genotype',
	'has_search_result',
	'supports_retrain',
];

export function isActiveTaskStatus(status?: string | null): boolean {
	return !!status && ACTIVE_STATUSES.has(status);
}

/** 合并任务补丁到表格行(原地更新, 避免整表重载) */
export function mergeTaskRowPatch(row: Record<string, unknown>, patch: Record<string, unknown>) {
	for (const key of LIST_ROW_PATCH_KEYS) {
		if (Object.prototype.hasOwnProperty.call(patch, key)) {
			row[key] = patch[key];
		}
	}
}

/** 当前页中仍显示为活动态的行(可能已完成但尚未同步) */
export function collectStaleActiveRowIds(tableData: Array<{ id?: number; status?: string }>): number[] {
	return tableData.filter((r) => r.id != null && isActiveTaskStatus(r.status)).map((r) => r.id!);
}

/**
 * 按 id 拉取最新任务并原地 patch 当前页对应行
 * @returns 实际更新成功的 id
 */
export async function refreshTaskRowsByIds(
	crudExpose: { getTableData?: () => Array<{ id?: number }> },
	ids: number[],
): Promise<number[]> {
	const uniqueIds = [...new Set(ids.filter((id) => id > 0))];
	if (!uniqueIds.length) return [];

	const tableData = crudExpose.getTableData?.() || [];
	if (!tableData.length) return [];

	const rowById = new Map<number, Record<string, unknown>>();
	for (const row of tableData) {
		if (row.id != null) rowById.set(row.id, row as Record<string, unknown>);
	}

	const targets = uniqueIds.filter((id) => rowById.has(id));
	if (!targets.length) return [];

	const results = await Promise.allSettled(targets.map((id) => GetObj(id)));
	const updated: number[] = [];
	results.forEach((res, i) => {
		const id = targets[i];
		const row = rowById.get(id);
		if (!row) return;
		if (res.status === 'fulfilled' && res.value?.data) {
			mergeTaskRowPatch(row, res.value.data as Record<string, unknown>);
			updated.push(id);
		}
	});
	return updated;
}

/** 根据活动任务 id 与当前页 stale 行, 计算需要 patch 的行 id */
export function resolveRowRefreshIds(
	tableData: Array<{ id?: number; status?: string }>,
	activeIds: number[],
	includeStaleActive = true,
): number[] {
	const onPageIds = new Set(tableData.map((r) => r.id).filter((id): id is number => id != null));
	const ids = new Set<number>();
	for (const id of activeIds) {
		if (onPageIds.has(id)) ids.add(id);
	}
	if (includeStaleActive) {
		for (const id of collectStaleActiveRowIds(tableData)) {
			ids.add(id);
		}
	}
	return [...ids];
}
