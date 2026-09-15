/** NAS 算法能力声明 — 与后端 get_effective_capabilities 对齐, 数据以 API 为准 */

export type SearchStepsMode = 'epochs' | 'warmup_plus_samples' | 'num_cycles' | string;

export type AlgorithmCapabilities = {
	phases?: string[];
	features?: string[];
	presets?: string[];
	result_type?: string;
	search_steps?: SearchStepsMode;
	search_steps_fields?: string[];
	baseline_peers?: string[];
};

export function normalizeCapabilities(
	raw?: AlgorithmCapabilities | null,
	_code?: string,
): Required<AlgorithmCapabilities> {
	const base = raw || {};
	return {
		phases: base.phases?.length ? [...base.phases] : ['search'],
		features: base.features?.length ? [...base.features] : ['training_curves'],
		presets: base.presets ? [...base.presets] : [],
		result_type: base.result_type || 'generic',
		search_steps: base.search_steps || 'epochs',
		search_steps_fields: base.search_steps_fields?.length
			? [...base.search_steps_fields]
			: base.search_steps === 'warmup_plus_samples'
				? ['warmup_epochs', 'num_samples']
				: ['epochs'],
		baseline_peers: base.baseline_peers?.length ? [...base.baseline_peers] : [],
	};
}

export function getSearchStepsMode(caps?: AlgorithmCapabilities | null, code?: string): SearchStepsMode {
	return normalizeCapabilities(caps, code).search_steps;
}

export function usesWarmupPlusSamples(caps?: AlgorithmCapabilities | null, code?: string): boolean {
	return getSearchStepsMode(caps, code) === 'warmup_plus_samples';
}

export function supportsPhase(caps: AlgorithmCapabilities | undefined, phase: string): boolean {
	return normalizeCapabilities(caps).phases.includes(phase);
}

export function hasFeature(caps: AlgorithmCapabilities | undefined, feature: string, code?: string): boolean {
	return normalizeCapabilities(caps, code).features.includes(feature);
}

export function hasPresets(caps: AlgorithmCapabilities | undefined, code?: string): boolean {
	const n = normalizeCapabilities(caps, code);
	return hasFeature(n, 'presets', code) || n.presets.length > 0;
}

/** 从任务行解析能力(优先 API algorithm_capabilities) */
export function getTaskCapabilities(task: {
	algorithm_code?: string;
	algorithm?: { code?: string; capabilities_normalized?: AlgorithmCapabilities };
	algorithm_capabilities?: AlgorithmCapabilities;
} | null | undefined): Required<AlgorithmCapabilities> {
	const code = task?.algorithm_code || task?.algorithm?.code;
	const raw =
		task?.algorithm_capabilities ||
		task?.algorithm?.capabilities_normalized ||
		null;
	return normalizeCapabilities(raw, code);
}

/** 任务是否可发起重训(算法支持 + 已有搜索结果) */
export function taskSupportsRetrain(
	task: { status?: string; has_search_result?: boolean; has_genotype?: boolean; supports_retrain?: boolean } | null | undefined,
	result?: { genotype?: unknown; result_payload?: unknown; result_summary?: unknown } | null,
): boolean {
	if (!task) return false;
	if (!supportsPhase(getTaskCapabilities(task as any), 'retrain')) return false;
	if (result?.genotype || result?.result_payload || result?.result_summary) return true;
	if (task.has_search_result != null) return !!task.has_search_result;
	if (task.has_genotype != null) return !!task.has_genotype;
	if (task.supports_retrain != null) return !!task.supports_retrain;
	return false;
}
