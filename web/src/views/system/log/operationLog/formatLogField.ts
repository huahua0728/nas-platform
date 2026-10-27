/** 操作日志详情：将 JSON / Python dict / 对象转为可读多行文本 */

function tryParseLooseObject(text: string): unknown | undefined {
	const trimmed = text.trim();
	if (!trimmed) return undefined;
	try {
		return JSON.parse(trimmed);
	} catch {
		// 历史日志常见 Python repr: {'id': 30}
	}
	try {
		return JSON.parse(trimmed.replace(/'/g, '"'));
	} catch {
		return undefined;
	}
}

export function prettyPrintLogValue(raw: unknown): string {
	if (raw === null || raw === undefined) return '';
	if (typeof raw === 'object') {
		try {
			return JSON.stringify(raw, null, 2);
		} catch {
			return String(raw);
		}
	}
	const text = String(raw).trim();
	if (!text) return '';
	const parsed = tryParseLooseObject(text);
	if (parsed !== undefined) {
		try {
			return JSON.stringify(parsed, null, 2);
		} catch {
			return text;
		}
	}
	return text;
}
