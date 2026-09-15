/**
 * 参数预设: 以 API preset_catalog 为唯一数据源(后端 algorithms/presets.py)。
 * 本地仅保留类型、推断逻辑与兜底文案, 避免与后端双份常量漂移。
 */

import {
	type AlgorithmCapabilities,
	normalizeCapabilities,
	usesWarmupPlusSamples,
} from './capabilities';

export type DartsPreset = 'quick' | 'demo' | 'paper';
export type SearchPreset = DartsPreset;

export type PresetCatalog = {
	labels?: Record<SearchPreset, string>;
	search?: Record<SearchPreset, Record<string, any>>;
	retrain?: Record<SearchPreset, Record<string, any>>;
	search_hints?: Record<SearchPreset, string>;
	retrain_hints?: Record<SearchPreset, string>;
	notes?: { retrain_scale?: string };
};

const DEFAULT_PRESET_LABELS: Record<SearchPreset, string> = {
	quick: '快速验证(CPU)',
	demo: '中间档(CPU)',
	paper: '标准配置',
};

/** @deprecated 请用 getPresetLabels(algo, code); 保留兼容旧引用 */
export const PRESET_LABELS = DEFAULT_PRESET_LABELS;

const FALLBACK_RETRAIN_SCALE_NOTE =
	'搜索期常用小网络加速; paper 档重训可使用更大网络评估派生架构, 与搜索 init_channels/layers 不同属正常设计。';

/** 优先使用 API preset_catalog */
export function resolvePresetCatalog(algo?: { preset_catalog?: PresetCatalog; code?: string } | null, code?: string) {
	if (algo?.preset_catalog) return algo.preset_catalog;
	return null;
}

export function getPresetLabels(
	algo?: { preset_catalog?: PresetCatalog; code?: string } | null,
	code?: string,
): Record<SearchPreset, string> {
	return resolvePresetCatalog(algo, code)?.labels || DEFAULT_PRESET_LABELS;
}

export function getRetrainScaleNote(
	algo?: { preset_catalog?: PresetCatalog; code?: string } | null,
	code?: string,
): string {
	return resolvePresetCatalog(algo, code)?.notes?.retrain_scale || FALLBACK_RETRAIN_SCALE_NOTE;
}

const SEARCH_MATCH_KEYS = ['epochs', 'init_channels', 'layers', 'batch_size', 'first_order', 'max_batches'] as const;
const RSPS_SEARCH_MATCH_KEYS = [
	'warmup_epochs',
	'num_samples',
	'init_channels',
	'layers',
	'batch_size',
	'max_batches',
	'valid_max_batches',
] as const;

function sameBatchLimit(a: any, b: any) {
	const na = a === '' || a === undefined || a === null ? null : Number(a);
	const nb = b === '' || b === undefined || b === null ? null : Number(b);
	return na === nb || (Number.isNaN(na) && Number.isNaN(nb));
}

function inferPresetFromMap(
	params: Record<string, any> | null | undefined,
	presetMap: Record<string, Record<string, any>> | undefined,
	matchKeys: readonly string[],
	heavyKeys: string[] = ['epochs'],
): SearchPreset {
	if (!presetMap || !Object.keys(presetMap).length) return 'demo';
	const p = params || {};
	let best: SearchPreset = 'demo';
	let bestScore = -1;
	(Object.keys(presetMap) as SearchPreset[]).forEach((key) => {
		const preset = presetMap[key];
		let score = 0;
		for (const k of matchKeys) {
			if (k === 'max_batches' || k === 'valid_max_batches') {
				if (sameBatchLimit(p[k], preset[k])) score += 2;
			} else if (heavyKeys.includes(k) && Number(p[k]) === Number(preset[k])) {
				score += 3;
			} else if (p[k] === preset[k] || Number(p[k]) === Number(preset[k])) {
				score += 1;
			}
		}
		if (score > bestScore) {
			bestScore = score;
			best = key;
		}
	});
	return best;
}

export function inferRspsSearchPreset(
	params: Record<string, any> | null | undefined,
	catalog?: PresetCatalog | null,
): SearchPreset {
	return inferPresetFromMap(params, catalog?.search, RSPS_SEARCH_MATCH_KEYS, ['warmup_epochs', 'num_samples']);
}

export function inferDartsSearchPreset(
	params: Record<string, any> | null | undefined,
	catalog?: PresetCatalog | null,
): SearchPreset {
	return inferPresetFromMap(params, catalog?.search, SEARCH_MATCH_KEYS, ['epochs']);
}

export function inferSearchPreset(
	caps: AlgorithmCapabilities | undefined,
	params: Record<string, any> | null | undefined,
	code?: string,
	algo?: { preset_catalog?: PresetCatalog; code?: string } | null,
): SearchPreset {
	const catalog = resolvePresetCatalog(algo, code);
	return usesWarmupPlusSamples(caps, code)
		? inferRspsSearchPreset(params, catalog)
		: inferDartsSearchPreset(params, catalog);
}

export function inheritRetrainFromSearch(
	searchParams: Record<string, any> | null | undefined,
	retrainParams: Record<string, any>,
) {
	const merged = { ...retrainParams };
	const keys = ['init_channels', 'layers'] as const;
	keys.forEach((key) => {
		if (searchParams?.[key] != null && searchParams[key] !== '' && (merged[key] == null || merged[key] === '')) {
			merged[key] = searchParams[key];
		}
	});
	return merged;
}

export function retrainParamsFromSearch(
	searchParams: Record<string, any> | null | undefined,
	caps?: AlgorithmCapabilities | null,
	code?: string,
	algo?: { preset_catalog?: PresetCatalog; code?: string } | null,
) {
	const preset = inferSearchPreset(caps, searchParams, code, algo);
	const retrainMap = getRetrainPresetsForAlgorithm(caps, code, algo);
	return {
		preset,
		params: inheritRetrainFromSearch(searchParams, {
			...(retrainMap[preset] || {}),
			device: searchParams?.device || 'auto',
		}),
	};
}

export function applyPresetToParams(schema: Record<string, any>, params: Record<string, any>, preset: Record<string, any>) {
	for (const key of Object.keys(schema || {})) {
		if (Object.prototype.hasOwnProperty.call(preset, key)) {
			params[key] = preset[key];
		}
	}
}

export function getSearchPresetsForAlgorithm(
	caps?: AlgorithmCapabilities | null,
	code?: string,
	algo?: { preset_catalog?: PresetCatalog; code?: string } | null,
) {
	const catalog = resolvePresetCatalog(algo, code);
	return catalog?.search || {};
}

export function getSearchPresetHintsForAlgorithm(
	caps?: AlgorithmCapabilities | null,
	code?: string,
	algo?: { preset_catalog?: PresetCatalog; code?: string } | null,
) {
	const catalog = resolvePresetCatalog(algo, code);
	return catalog?.search_hints || {};
}

export function getRetrainPresetsForAlgorithm(
	caps?: AlgorithmCapabilities | null,
	code?: string,
	algo?: { preset_catalog?: PresetCatalog; code?: string } | null,
) {
	const catalog = resolvePresetCatalog(algo, code);
	return catalog?.retrain || {};
}

export function getRetrainPresetHintsForAlgorithm(
	caps?: AlgorithmCapabilities | null,
	code?: string,
	algo?: { preset_catalog?: PresetCatalog; code?: string } | null,
) {
	const catalog = resolvePresetCatalog(algo, code);
	return catalog?.retrain_hints || {};
}

/** 由 capabilities.search_steps_fields 对应字段求和 */
export function resolveSearchTotalSteps(
	caps: AlgorithmCapabilities | undefined,
	params: Record<string, any>,
	code?: string,
): number {
	const normalized = normalizeCapabilities(caps, code);
	const fields = normalized.search_steps_fields?.length
		? normalized.search_steps_fields
		: usesWarmupPlusSamples(caps, code)
			? ['warmup_epochs', 'num_samples']
			: ['epochs'];
	return fields.reduce((sum, key) => sum + (Number(params[key]) || 0), 0);
}
