import * as api from './api';
import { DATA_SOURCE_DICT } from './dataSource';
import { dict, UserPageQuery, AddReq, DelReq, EditReq, CreateCrudOptionsProps, CreateCrudOptionsRet } from '@fast-crud/fast-crud';
import { ElMessageBox } from 'element-plus';
import { truncateCellColumn } from '../shared/tableTruncateColumn';

export const createCrudOptions = function ({ crudExpose }: CreateCrudOptionsProps): CreateCrudOptionsRet {
	const pageRequest = async (query: UserPageQuery) => {
		const params = { ...query } as Record<string, any>;
		const dataSourceType = params.data_source_type;
		if (params.keyword) {
			params.search = params.keyword;
			delete params.keyword;
		}
		delete params.data_source_type;

		if (dataSourceType) {
			const res: any = await api.GetList({ ...params, page: 1, limit: 999 });
			const rows = (res.data || []).filter((row: any) => row.data_source_type === dataSourceType);
			const page = Number(params.page) || 1;
			const limit = Number(params.limit) || 20;
			const start = (page - 1) * limit;
			return { ...res, data: rows.slice(start, start + limit), total: rows.length };
		}
		return await api.GetList(params);
	};
	const editRequest = async ({ form, row }: EditReq) => {
		form.id = row.id;
		return await api.UpdateObj(form);
	};
	const delRequest = async ({ row }: DelReq) => {
		return await api.DelObj(row.id);
	};
	const addRequest = async ({ form }: AddReq) => {
		return await api.AddObj(form);
	};

	return {
		crudOptions: {
			request: { pageRequest, addRequest, editRequest, delRequest },
			search: {
				show: false,
			},
			table: {
				remove: {
					confirmTitle: '确认删除',
					confirmFn: async ({ row }: any) => {
						const name = row?.name || row?.code || '该数据集';
						await ElMessageBox.confirm(`确定删除数据集「${name}」吗？删除后不可恢复。`, '确认删除', {
							type: 'warning',
							confirmButtonText: '确认',
							cancelButtonText: '取消',
						});
					},
				},
			},
			rowHandle: {
				fixed: 'right',
				width: 220,
				buttons: {
					view: { type: 'text' },
					edit: { type: 'text' },
					remove: { type: 'text' },
				},
			},
			columns: {
				_index: {
					title: '序号',
					form: { show: false },
					column: {
						align: 'center',
						width: '70px',
						columnSetDisabled: true,
						formatter: (context) => {
							let index = context.index ?? 1;
							let pagination = crudExpose!.crudBinding.value.pagination;
							// @ts-ignore
							return ((pagination.currentPage ?? 1) - 1) * pagination.pageSize + index + 1;
						},
					},
				},
				name: {
					title: '数据集名称',
					search: { show: false },
					column: {
						minWidth: 140,
						slot: true,
					},
					form: { rules: [{ required: true, message: '数据集名称必填' }] },
				},
				data_source_type: {
					title: '数据来源',
					type: 'dict-select',
					dict: dict({ data: [...DATA_SOURCE_DICT] }),
					column: { minWidth: 118, align: 'center' },
					form: { show: false },
					addForm: { show: false },
					viewForm: {
						show: true,
						component: { props: { disabled: true } },
						helper: '根据数据集标识自动判定, 创建后不可修改',
					},
					editForm: {
						show: true,
						component: { props: { disabled: true } },
						helper: '根据数据集标识自动判定, 不可手动修改',
					},
				},
				code: {
					title: '数据集标识',
					search: { show: false },
					column: { minWidth: 110 },
					form: { rules: [{ required: true, message: '数据集标识必填' }] },
				},
				task_type: {
					title: '任务类型',
					search: { show: false },
					type: 'dict-select',
					dict: dict({
						data: [
							{ value: 'classification', label: '图像分类', color: 'primary' },
							{ value: 'detection', label: '目标检测', color: 'success' },
							{ value: 'segmentation', label: '图像分割', color: 'warning' },
							{ value: 'other', label: '其他', color: 'info' },
						],
					}),
					column: { minWidth: 100, align: 'center' },
				},
				path: {
					title: '数据路径',
					type: 'input',
					column: { minWidth: 200, showOverflowTooltip: true },
					form: {
						helper:
							'CIFAR/MNIST/EMNIST/KMNIST/STL-10/Food-101/Aircraft/Places365 等留空自动下载; ImageNet16-120/1k/100/10 必填 path; ImageFolder 必填 path',
					},
				},
				num_classes: {
					title: '类别数',
					type: 'number',
					column: { minWidth: 80, align: 'center' },
					form: { value: 10 },
				},
				image_size: {
					title: '图像尺寸',
					type: 'number',
					column: { minWidth: 90, align: 'center' },
					form: { value: 32 },
				},
				status: {
					title: '状态',
					search: { show: false },
					type: 'dict-switch',
					dict: dict({
						data: [
							{ value: true, label: '启用', color: 'success' },
							{ value: false, label: '停用', color: 'danger' },
						],
					}),
					column: { minWidth: 80, align: 'center' },
					form: { value: true },
				},
				description: {
					title: '描述',
					type: 'textarea',
					column: truncateCellColumn({
						width: 180,
						lines: 2,
						getText: (row) => row.description || '',
					}),
					form: {
						col: { span: 24 },
						component: {
							props: {
								rows: 5,
								autosize: { minRows: 5, maxRows: 10 },
								style: { fontSize: '14px', lineHeight: '1.6' },
							},
						},
					},
				},
			},
		},
	};
};
