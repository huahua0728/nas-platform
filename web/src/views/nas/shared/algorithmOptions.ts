import { GetAll as GetAlgorithms } from '../algorithm/api';

export type AlgorithmDictOption = { value: string; label: string };

/** 任务列表「算法」筛选项: 仅启用算法, value=code */
export async function fetchAlgorithmDictOptions(): Promise<AlgorithmDictOption[]> {
	const res: any = await GetAlgorithms();
	return (res.data || [])
		.filter((a: any) => a.status !== false)
		.map((a: any) => ({
			value: a.code,
			label: a.name || a.code,
		}));
}
