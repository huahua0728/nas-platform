import type { LocationQuery, LocationQueryValue } from 'vue-router';
import type { CreateTaskPreset } from './types';

export type TaskDrawer = 'detail' | 'log';

export type TaskListFilters = {
	taskName: string;
	status: string;
	algorithmCode: string;
};

export type ParsedTaskRoute = {
	action: string;
	taskId: number | null;
	drawer: TaskDrawer | '';
	tab: string;
	compareIds: number[];
	filters: TaskListFilters;
	viewMode: 'table' | 'card' | '';
	createPreset: CreateTaskPreset;
};

const DRAWER_QUERY_KEYS = ['taskId', 'drawer', 'tab', 'compare'] as const;
const ACTION_QUERY_KEYS = ['action', 'prefill_algorithm', 'prefill_dataset'] as const;
export const EPHEMERAL_QUERY_KEYS = [...DRAWER_QUERY_KEYS, ...ACTION_QUERY_KEYS] as const;

export function isEphemeralRouteQuery(query: Record<string, string>): boolean {
	const keys = Object.keys(query);
	if (!keys.length) return false;
	return keys.every((key) => (EPHEMERAL_QUERY_KEYS as readonly string[]).includes(key));
}

/** 与 tagsView setTagsViewHighlight 一致的 url 标识, 用于清理弹层关闭后的残留标签 */
export function buildTagsViewUrl(path: string, query: Record<string, string>): string {
	if (!Object.keys(query).length) return path;
	let suffix = '';
	for (const key in query) suffix += query[key];
	return `${path}-${suffix}`;
}

export function queryStr(value: LocationQueryValue | LocationQueryValue[] | undefined): string {
	if (Array.isArray(value)) return value[0] || '';
	return value || '';
}

export function parseCompareIds(raw: string): number[] {
	return raw
		.split(',')
		.map((part) => parseInt(part.trim(), 10))
		.filter((id) => !Number.isNaN(id));
}

export function parseTaskRouteQuery(query: LocationQuery): ParsedTaskRoute {
	const taskIdRaw = queryStr(query.taskId);
	const parsedId = taskIdRaw ? parseInt(taskIdRaw, 10) : NaN;
	const drawer = queryStr(query.drawer);
	const view = queryStr(query.view);

	const prefillAlgorithm = queryStr(query.prefill_algorithm);
	const prefillDataset = queryStr(query.prefill_dataset);

	return {
		action: queryStr(query.action),
		taskId: Number.isNaN(parsedId) ? null : parsedId,
		drawer: drawer === 'detail' || drawer === 'log' ? drawer : '',
		tab: queryStr(query.tab) || 'overview',
		compareIds: parseCompareIds(queryStr(query.compare)),
		filters: {
			taskName: queryStr(query.task_name),
			status: queryStr(query.status),
			algorithmCode: queryStr(query.algorithm),
		},
		viewMode: view === 'table' || view === 'card' ? view : '',
		createPreset: {
			algorithmCode: prefillAlgorithm || undefined,
			datasetCode: prefillDataset || undefined,
		},
	};
}

export function buildCreateRoutePreset(preset: CreateTaskPreset): Record<string, string> {
	const query: Record<string, string> = { action: 'create' };
	if (preset.algorithmCode) query.prefill_algorithm = preset.algorithmCode;
	if (preset.datasetCode) query.prefill_dataset = preset.datasetCode;
	return query;
}

export function locationQueryToRecord(query: LocationQuery): Record<string, string> {
	const record: Record<string, string> = {};
	for (const [key, value] of Object.entries(query)) {
		const text = queryStr(value as LocationQueryValue | LocationQueryValue[]);
		if (text) record[key] = text;
	}
	return record;
}

export function mergeTaskRouteQuery(
	current: LocationQuery,
	patch: Record<string, string | number | undefined | null>,
): Record<string, string> {
	const next = locationQueryToRecord(current);
	for (const [key, value] of Object.entries(patch)) {
		if (value === undefined || value === null || value === '') {
			delete next[key];
		} else {
			next[key] = String(value);
		}
	}
	return next;
}

export function clearDrawerRouteQuery(current: LocationQuery): Record<string, string> {
	const next = locationQueryToRecord(current);
	for (const key of [...DRAWER_QUERY_KEYS, ...ACTION_QUERY_KEYS]) {
		delete next[key];
	}
	return next;
}

export function buildListQueryParams(filters: TaskListFilters): Record<string, string> {
	const params: Record<string, string> = {};
	const name = filters.taskName.trim();
	if (name) params.task_name = name;
	if (filters.status) params.status = filters.status;
	if (filters.algorithmCode) params['algorithm__code'] = filters.algorithmCode;
	return params;
}
