/** 参数 schema 摘要: 中文标签列表 */
export function formatSchemaSummary(schema?: Record<string, any>): string {
	const labels = Object.values(schema || {})
		.map((v: any) => v?.label)
		.filter(Boolean);
	return labels.length ? `${labels.join('、')} (共${labels.length}项)` : '';
}

/** 默认参数摘要: label=value 列表 */
export function formatDefaultParamsSummary(row: any): string {
	const schema = row.params_schema || {};
	const params = row.default_params || {};
	const pairs = Object.entries(params).map(([k, v]) => `${(schema as any)[k]?.label || k}=${v}`);
	return pairs.length ? pairs.join('、') : '';
}
