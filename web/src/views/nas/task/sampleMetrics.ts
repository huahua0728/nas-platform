/** 采样搜索阶段指标提取(sample_metrics 能力驱动, 非 RSPS 专属) */

import { genotypePlainText, type DiscreteGenotype } from './arch';
import { hasFeature, type AlgorithmCapabilities } from './capabilities';
import type { GenotypeDict } from './types';

export type SampleMetricPoint = {
	step: number;
	sample: number;
	val_acc: number;
	is_best?: boolean;
	genotype?: any;
	phase?: string;
};

/** 搜索期指标是否含采样步(有数据才展示采样柱状图) */
export function hasSampleMetrics(
	metrics: any[],
	caps?: AlgorithmCapabilities | null,
	code?: string,
): boolean {
	if (caps && !hasFeature(caps, 'sample_metrics', code)) return false;
	return extractSamplePoints(metrics).length > 0;
}

function dictToDiscreteGenotype(g: GenotypeDict | null | undefined): DiscreteGenotype | null {
	if (!g?.normal?.length) return null;
	return {
		normal: g.normal.map((e) => ({ op: e.op, from: e.from })),
		normal_concat: g.normal_concat || [],
		reduce: (g.reduce || []).map((e) => ({ op: e.op, from: e.from })),
		reduce_concat: g.reduce_concat || [],
	};
}

export function formatGenotypeText(genotype: GenotypeDict | string | null | undefined): string {
	if (!genotype) return '';
	if (typeof genotype === 'string') return genotype;
	const discrete = dictToDiscreteGenotype(genotype);
	if (discrete) return genotypePlainText(discrete);
	try {
		return JSON.stringify(genotype, null, 2);
	} catch {
		return String(genotype);
	}
}

/** 从 NasMetric 或 result_payload.sample_history 提取各采样架构的验证精度 */
export function extractSamplePoints(metrics: any[], result?: any): SampleMetricPoint[] {
	const searchMetrics = (metrics || []).filter((m: any) => (m.phase || 'search') === 'search');
	const fromMetrics: SampleMetricPoint[] = searchMetrics
		.filter(
			(m: any) =>
				m.extra?.phase === 'sample' ||
				m.extra?.phase === 'cycle' ||
				m.extra?.phase === 'init' ||
				(m.train_loss == null && m.val_acc != null && m.extra?.sample_idx != null) ||
				(m.train_loss == null && m.val_acc != null && m.extra?.cycle_idx != null),
		)
		.map((m: any) => ({
			step: m.epoch,
			sample: Number(
				m.extra?.sample_idx ?? m.extra?.cycle_idx ?? m.extra?.init_idx ?? m.epoch,
			),
			val_acc: Number(m.val_acc),
			is_best: !!m.extra?.is_best,
			genotype: m.extra?.genotype,
			phase: m.extra?.phase as string | undefined,
		}))
		.sort((a, b) => a.step - b.step);

	if (fromMetrics.length) {
		return markBestSample(fromMetrics, result?.best_epoch);
	}

	const history = result?.result_payload?.sample_history ?? result?.result_payload?.cycle_history;
	if (!Array.isArray(history) || !history.length) return [];

	const points: SampleMetricPoint[] = history.map((h: any, i: number) => ({
		step: Number(h.step ?? i + 2),
		sample: Number(h.cycle ?? h.sample ?? i + 1),
		val_acc: Number(h.val_acc),
		genotype: h.genotype,
		phase: h.phase,
	}));
	return markBestSample(points, result?.best_epoch);
}

function markBestSample(points: SampleMetricPoint[], bestEpoch?: number | null): SampleMetricPoint[] {
	if (!points.length) return points;
	let bestIdx = points.findIndex((p) => p.is_best);
	if (bestIdx < 0 && bestEpoch != null) {
		bestIdx = points.findIndex((p) => p.step === bestEpoch);
	}
	if (bestIdx < 0) {
		bestIdx = points.reduce((bi, p, i, arr) => (p.val_acc > arr[bi].val_acc ? i : bi), 0);
	}
	return points.map((p, i) => ({ ...p, is_best: i === bestIdx }));
}

/** 预热步是否使用随机 probe 验证(曲线 val acc 仅供参考) */
export function metricHasProbeValAcc(metric: any): boolean {
	return !!(metric?.extra?.val_probe || metric?.extra?.val_acc_note);
}
