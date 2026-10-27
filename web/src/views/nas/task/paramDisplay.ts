import type { SchemaField } from './types';

/** 常见参数键中文标签(无 schema 或 schema 未含 label 时使用) */
const PARAM_KEY_LABELS: Record<string, string> = {
	batch_size: '批大小',
	max_batches: '每轮最大批数',
	valid_max_batches: '验证每步最大批数',
	celery_queue: '队列',
};

/** 将标签中的英文 batch 统一为「批数」(兼容历史 schema 如「每轮最大 batch 数」) */
export function normalizeParamLabel(label: string): string {
	return label
		.replace(/batch\s*数/gi, '批数')
		.replace(/\bbatch\b/gi, '批数')
		.replace(/批数\s+数/g, '批数')
		.replace(/批次数/g, '批数')
		.replace(/^Celery\s*队列$/, '队列');
}

/** 任务参数展示值(布尔转是/否, 空值占位) */
export function formatParamValue(value: unknown): string {
	if (value === null || value === undefined || value === '') return '—';
	if (typeof value === 'boolean') return value ? '是' : '否';
	return String(value);
}

/** 参数键 -> 中文标签, 无 schema 时回退原键名 */
export function getParamLabel(key: string, schema?: Record<string, SchemaField>): string {
	const raw = schema?.[key]?.label || PARAM_KEY_LABELS[key] || key;
	return normalizeParamLabel(raw);
}

/** 将 task.params 转为带中文标签的展示列表 */
export function buildParamDisplayList(
	params: Record<string, unknown> | undefined | null,
	schema?: Record<string, SchemaField>,
): Array<{ key: string; label: string; display: string }> {
	if (!params) return [];
	return Object.entries(params).map(([key, value]) => ({
		key,
		label: getParamLabel(key, schema),
		display: formatParamValue(value),
	}));
}
