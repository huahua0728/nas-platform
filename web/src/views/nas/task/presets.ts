/** DARTS 参数预设: 快速验证跑通流程, 中间档观察架构演化, 标准配置接近论文规模 */

export type DartsPreset = 'quick' | 'demo' | 'paper';

export const DARTS_SEARCH_PRESETS: Record<DartsPreset, Record<string, any>> = {
	quick: {
		epochs: 3,
		init_channels: 8,
		layers: 4,
		batch_size: 32,
		first_order: true,
		max_batches: 8,
	},
	demo: {
		epochs: 15,
		init_channels: 8,
		layers: 4,
		batch_size: 32,
		first_order: true,
		max_batches: 32,
	},
	paper: {
		epochs: 50,
		init_channels: 16,
		layers: 8,
		batch_size: 96,
		first_order: false,
		max_batches: undefined,
	},
};

export const DARTS_RETRAIN_PRESETS: Record<DartsPreset, Record<string, any>> = {
	quick: {
		epochs: 5,
		init_channels: 8,
		layers: 4,
		batch_size: 32,
		auxiliary: false,
		max_batches: 8,
	},
	demo: {
		epochs: 20,
		init_channels: 8,
		layers: 4,
		batch_size: 32,
		auxiliary: false,
		max_batches: 32,
	},
	paper: {
		epochs: 100,
		init_channels: 36,
		layers: 20,
		batch_size: 96,
		auxiliary: true,
		max_batches: undefined,
	},
};

export const DARTS_SEARCH_PRESET_HINTS: Record<DartsPreset, string> = {
	quick: '少轮次/小网络, 数分钟内能看到曲线, 仅用于跑通流程',
	demo: '15 轮、每轮 32 batch, CPU 约数十分钟, 架构权重能开始分开',
	paper: '接近论文搜索规模, CPU 上会很慢',
};

export const DARTS_RETRAIN_PRESET_HINTS: Record<DartsPreset, string> = {
	quick: '缩小网络与轮次, 用于先跑通重训流程',
	demo: '20 轮、每轮 32 batch, CPU 可接受, 测试集精度比快速验证更有参考性',
	paper: '接近论文评估规模, CPU 上会很慢',
};

export const DARTS_PRESET_LABELS: Record<DartsPreset, string> = {
	quick: '快速验证(CPU)',
	demo: '中间档(CPU)',
	paper: '标准配置',
};

const SEARCH_MATCH_KEYS = ['epochs', 'init_channels', 'layers', 'batch_size', 'first_order', 'max_batches'] as const;

function sameBatchLimit(a: any, b: any) {
	const na = a === '' || a === undefined || a === null ? null : Number(a);
	const nb = b === '' || b === undefined || b === null ? null : Number(b);
	return na === nb || (Number.isNaN(na) && Number.isNaN(nb));
}

export function inferDartsSearchPreset(params: Record<string, any> | null | undefined): DartsPreset {
	const p = params || {};
	let best: DartsPreset = 'demo';
	let bestScore = -1;
	(Object.keys(DARTS_SEARCH_PRESETS) as DartsPreset[]).forEach((key) => {
		const preset = DARTS_SEARCH_PRESETS[key];
		let score = 0;
		for (const k of SEARCH_MATCH_KEYS) {
			if (k === 'max_batches') {
				if (sameBatchLimit(p[k], preset[k])) score += 2;
			} else if (k === 'epochs' && Number(p[k]) === Number(preset[k])) {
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

export function retrainParamsFromSearch(searchParams: Record<string, any> | null | undefined) {
	const preset = inferDartsSearchPreset(searchParams);
	return {
		preset,
		params: {
			...DARTS_RETRAIN_PRESETS[preset],
			device: searchParams?.device || 'auto',
		},
	};
}

export function applyPresetToParams(schema: Record<string, any>, params: Record<string, any>, preset: Record<string, any>) {
	for (const key of Object.keys(schema || {})) {
		if (Object.prototype.hasOwnProperty.call(preset, key)) {
			params[key] = preset[key];
		}
	}
}
