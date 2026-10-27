/** 与后端 nas.datasets.meta 保持一致 */
export type DatasetDataSourceType = 'auto' | 'manual_path' | 'manual_download';

export const DATA_SOURCE_DICT = [
	{ value: 'auto', label: '自动下载', color: 'success' },
	{ value: 'manual_path', label: '需配置路径', color: 'warning' },
	{ value: 'manual_download', label: '需手动下载', color: 'danger' },
] as const;

export function datasetNameClass(type?: DatasetDataSourceType): string {
	if (type === 'manual_path') return 'nas-dataset-name--manual-path';
	if (type === 'manual_download') return 'nas-dataset-name--manual-download';
	return '';
}
