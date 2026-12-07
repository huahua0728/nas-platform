/** 采样/控制器/进化搜索阶段指标提取(sample_metrics 能力驱动) */

import { genotypePlainText, type DiscreteGenotype } from './arch';
import { getSearchStepsMode, getTaskCapabilities, hasFeature, type AlgorithmCapabilities } from './capabilities';
import type { GenotypeDict } from './types';

export type SampleSearchVizMode = 'random_sample' | 'rl_controller' | 'rl_episode' | 'evolution' | 'zero_cost' | 'bo';

export type SampleMetricPoint = {
	step: number;
	sample: number;
	val_acc: number;
	is_best?: boolean;
	genotype?: any;
	phase?: string;
};

/** 按算法 search_steps 决定架构分析文案与柱状图语义 */
export function resolveSampleSearchVizMode(
	caps?: AlgorithmCapabilities | null,
	code?: string,
): SampleSearchVizMode {
	const steps = getSearchStepsMode(caps, code);
	if (steps === 'num_samples') return 'zero_cost';
	if (steps === 'warmup_plus_controller_steps') return 'rl_controller';
	if (steps === 'num_episodes') return 'rl_episode';
	if (steps === 'warmup_population_cycles' || steps === 'num_cycles') return 'evolution';
	if (steps === 'warmup_init_iterations') return 'evolution';
	if (steps === 'warmup_plus_bo_iterations') return 'bo';
	return 'random_sample';
}

export function getArchAnalysisAlert(vizMode: SampleSearchVizMode): { title: string; description: string } {
	switch (vizMode) {
		case 'zero_cost':
			return {
				title: '本算法使用零成本代理搜索, 无需训练',
				description:
					'请查看下方「零成本代理打分」柱状图: 每个候选架构在随机初始化状态下直接计算代理分数, 分数越高预期性能越好; 代理分数非精度, 最终性能需重训验证。',
			};
		case 'rl_controller':
			return {
				title: '本算法使用 RL 控制器搜索, 无 alpha 架构演化',
				description:
					'请查看下方「控制器步评估」柱状图: 每步由策略网络采样子架构, 训练共享权重后在验证集估计精度并更新控制器。',
			};
		case 'rl_episode':
			return {
				title: '本算法使用 RL Episode 搜索, 无 alpha 架构演化',
				description: '请查看下方「Episode 评估」柱状图, 了解各 episode 采样子架构的验证精度。',
			};
		case 'evolution':
			return {
				title: '本算法使用进化搜索, 无 alpha 架构演化',
				description: '请查看下方「进化候选评估」柱状图, 了解初始种群与各进化轮次候选架构精度。',
			};
		case 'bo':
			return {
				title: '本算法使用贝叶斯优化搜索, 无 alpha 架构演化',
				description:
					'请查看下方「BO 候选评估」柱状图: 每轮由代理模型(GP/神经预测器)与采集函数选出候选架构, 再用超网共享权重评估精度。',
			};
		default:
			return {
				title: '本算法使用随机采样搜索, 无 alpha 架构演化',
				description: '请查看下方「采样架构评估」柱状图了解各候选架构精度。',
			};
	}
}

export function sampleMetricsSectionTitle(vizMode: SampleSearchVizMode): string {
	switch (vizMode) {
		case 'zero_cost':
			return '零成本代理打分';
		case 'rl_controller':
			return '控制器步评估';
		case 'rl_episode':
			return 'Episode 评估';
		case 'evolution':
			return '进化候选评估';
		case 'bo':
			return 'BO 候选评估';
		default:
			return '采样架构评估';
	}
}

export function sampleMetricsHint(vizMode: SampleSearchVizMode): string {
	switch (vizMode) {
		case 'zero_cost':
			return '每个随机候选架构不经训练, 直接用零成本代理指标打分; 柱越高表示该候选预期越好。点击柱子查看 genotype。';
		case 'rl_controller':
			return '预热后的每个控制器步采样子架构, 更新共享权重并在验证集上估计精度; 柱越高表示该步候选越好。点击柱子查看 genotype。';
		case 'rl_episode':
			return '每个 RL Episode 采样子架构并训练评估; 柱越高表示该 episode 候选越好。点击柱子查看 genotype。';
		case 'evolution':
			return '初始种群与各进化轮次产生候选架构, 在验证集上评估; 柱越高表示该候选越好。点击柱子查看 genotype。';
		case 'bo':
			return '每轮贝叶斯优化由采集函数(EI/预测均值)选出候选架构, 用超网共享权重在验证集上估计精度; 柱越高表示该候选越好。点击柱子查看 genotype。';
		default:
			return '预热后的每个采样步随机生成一个架构, 用超网共享权重在验证集上估计精度; 柱越高表示该候选架构越好。点击柱子查看 genotype。';
	}
}

export function labelSamplePoint(p: SampleMetricPoint): string {
	if (p.phase === 'controller') return `控制器 ${p.sample}`;
	if (p.phase === 'episode') return `Episode ${p.sample}`;
	if (p.phase === 'cycle') return `进化 ${p.sample}`;
	if (p.phase === 'bo') return `BO ${p.sample}`;
	if (p.phase === 'init') return `初始 ${p.sample}`;
	return `采样 ${p.sample}`;
}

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

function isCandidateSearchMetric(m: any): boolean {
	const phase = m.extra?.phase;
	if (phase === 'sample' || phase === 'cycle' || phase === 'init' || phase === 'controller' || phase === 'episode' || phase === 'bo') {
		return m.val_acc != null;
	}
	return (
		(m.train_loss == null && m.val_acc != null && m.extra?.sample_idx != null) ||
		(m.train_loss == null && m.val_acc != null && m.extra?.cycle_idx != null)
	);
}

function sampleIndexFromMetric(m: any): number {
	return Number(
		m.extra?.controller_step ??
			m.extra?.episode ??
		m.extra?.sample_idx ??
		m.extra?.cycle_idx ??
		m.extra?.bo_idx ??
		m.extra?.init_idx ??
		m.epoch,
	);
}

function pointsFromPayloadHistory(
	result: any,
	key: 'controller_history' | 'episode_history' | 'sample_history' | 'cycle_history' | 'bo_history',
	phase: string,
): SampleMetricPoint[] {
	const history = result?.result_payload?.[key];
	if (!Array.isArray(history) || !history.length) return [];
	const warmup = Number(result?.result_payload?.warmup_epochs ?? 0);
	return history.map((h: any, i: number) => {
		const localStep = Number(h.step ?? h.episode ?? h.sample ?? h.cycle ?? i + 1);
		const globalStep =
			phase === 'controller' || phase === 'episode' ? warmup + localStep : Number(h.step ?? i + 2);
		return {
			step: globalStep,
			sample: localStep,
			val_acc: Number(h.val_acc),
			genotype: h.genotype,
			phase,
		};
	});
}

/** 从 NasMetric 或 result_payload 历史提取各候选架构的验证精度 */
export function extractSamplePoints(metrics: any[], result?: any): SampleMetricPoint[] {
	const searchMetrics = (metrics || []).filter((m: any) => (m.phase || 'search') === 'search');
	const fromMetrics: SampleMetricPoint[] = searchMetrics
		.filter(isCandidateSearchMetric)
		.map((m: any) => ({
			step: m.epoch,
			sample: sampleIndexFromMetric(m),
			val_acc: Number(m.val_acc),
			is_best: !!m.extra?.is_best,
			genotype: m.extra?.genotype,
			phase: m.extra?.phase as string | undefined,
		}))
		.sort((a, b) => a.step - b.step);

	if (fromMetrics.length) {
		return markBestSample(enrichGenotypesFromHistory(fromMetrics, result), result?.best_epoch);
	}

	for (const [key, phase] of [
		['controller_history', 'controller'],
		['episode_history', 'episode'],
		['sample_history', 'sample'],
		['bo_history', 'bo'],
		['cycle_history', 'cycle'],
	] as const) {
		const points = pointsFromPayloadHistory(result, key, phase);
		if (points.length) {
			return markBestSample(points, result?.best_epoch);
		}
	}

	return [];
}

function enrichGenotypesFromHistory(points: SampleMetricPoint[], result?: any): SampleMetricPoint[] {
	const controller = result?.result_payload?.controller_history;
	const episodes = result?.result_payload?.episode_history;
	if (!Array.isArray(controller) && !Array.isArray(episodes)) return points;
	return points.map((p) => {
		if (p.genotype) return p;
		const pool = p.phase === 'episode' && Array.isArray(episodes) ? episodes : controller;
		if (!Array.isArray(pool)) return p;
		const hit = pool.find(
			(h: any) => Number(h.step ?? h.episode ?? h.sample) === p.sample,
		);
		return hit?.genotype ? { ...p, genotype: hit.genotype } : p;
	});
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

/** 零成本代理步指标: extra.score_name 仅由零成本搜索写入, val_acc 存的是代理分数而非精度 */
export function isZeroCostMetric(metric: any): boolean {
	return metric?.extra?.phase === 'sample' && !!metric?.extra?.score_name;
}

/** 零成本搜索结果: result_payload.score_name 由零成本 runner 写入 */
export function isZeroCostResult(result: any): boolean {
	return !!result?.result_payload?.score_name;
}

/** 任务行(含 metrics/result)是否为零成本代理任务 */
export function isZeroCostRow(row: { metrics?: any[]; result?: any } | null | undefined): boolean {
	if (!row) return false;
	return isZeroCostResult(row.result) || (row.metrics || []).some(isZeroCostMetric);
}

/** 从任务行能力声明判断零成本代理(列表/卡片/工作台等无 result 场景) */
export function isZeroCostTask(task: any): boolean {
	if (!task) return false;
	return resolveSampleSearchVizMode(getTaskCapabilities(task), task.algorithm_code) === 'zero_cost';
}
