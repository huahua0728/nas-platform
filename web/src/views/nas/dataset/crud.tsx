import * as api from './api';
import { dict, UserPageQuery, AddReq, DelReq, EditReq, CreateCrudOptionsProps, CreateCrudOptionsRet } from '@fast-crud/fast-crud';
import { ElMessageBox } from 'element-plus';

export const createCrudOptions = function ({ crudExpose }: CreateCrudOptionsProps): CreateCrudOptionsRet {
	const pageRequest = async (query: UserPageQuery) => {
		return await api.GetList(query);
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
					search: { show: true, component: { props: { clearable: true }, placeholder: '输入名称模糊搜索' } },
					column: { minWidth: 120 },
					form: { rules: [{ required: true, message: '数据集名称必填' }] },
				},
				code: {
					title: '数据集标识',
					search: { show: true, component: { props: { clearable: true }, placeholder: '输入标识模糊搜索' } },
					column: { minWidth: 110 },
					form: { rules: [{ required: true, message: '数据集标识必填' }] },
				},
				task_type: {
					title: '任务类型',
					search: { show: true },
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
							'内置集(CIFAR/MNIST)留空自动下载; ImageFolder 必填 path, 目录含 train/<类名>/ 与 test/<类名>/',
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
					search: { show: true },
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
					column: { minWidth: 180, showOverflowTooltip: true },
					form: { component: { props: { rows: 2 } } },
				},
			},
		},
	};
};
