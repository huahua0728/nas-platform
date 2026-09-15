/** 算法 supported_task_types 与数据集 task_type 兼容判断(与后端 validate_compatibility 对齐) */

export type TaskTypeCarrier = {
	task_type?: string | null;
};

export type AlgorithmTaskTypes = {
	supported_task_types?: string[] | null;
};

/** supported_task_types 为空表示不限制 */
export function isDatasetCompatibleWithAlgorithm(
	dataset: TaskTypeCarrier,
	algorithm: AlgorithmTaskTypes | null | undefined,
): boolean {
	if (!algorithm) return true;
	const supported = algorithm.supported_task_types;
	if (!supported?.length) return true;
	const taskType = dataset.task_type;
	if (!taskType) return true;
	return supported.includes(taskType);
}

export function filterDatasetsForAlgorithm<T extends TaskTypeCarrier>(
	datasets: T[],
	algorithm: AlgorithmTaskTypes | null | undefined,
): T[] {
	if (!algorithm) return datasets;
	return datasets.filter((d) => isDatasetCompatibleWithAlgorithm(d, algorithm));
}
