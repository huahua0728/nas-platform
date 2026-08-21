import * as api from './api';
import { dict, UserPageQuery, AddReq, DelReq, EditReq, CreateCrudOptionsProps, CreateCrudOptionsRet } from '@fast-crud/fast-crud';

export const createCrudOptions = function ({ crudExpose }: CreateCrudOptionsProps): CreateCrudOptionsRet {
	const pageRequest = async (query: UserPageQuery) => {
		return await api.GetList(query);
	};
	const editRequest = async ({ form, row }: EditReq) => {
		// 表单中 JSON 以字符串编辑, 提交前转回对象
		if (typeof form.params_schema === 'string') form.params_schema = JSON.parse(form.params_schema || '{}');
		if (typeof form.default_params === 'string') form.default_params = JSON.parse(form.default_params || '{}');
		form.id = row.id;
		return await api.UpdateObj(form);
	};
	const delRequest = async ({ row }: DelReq) => {
		return await api.DelObj(row.id);
	};
	const addRequest = async ({ form }: AddReq) => {
		if (typeof form.params_schema === 'string') form.params_schema = JSON.parse(form.params_schema || '{}');
		if (typeof form.default_params === 'string') form.default_params = JSON.parse(form.default_params || '{}');
		return await api.AddObj(form);
	};

	return {
		crudOptions: {
			request: { pageRequest, addRequest, editRequest, delRequest },
			form: {
				wrapper: { is: 'el-drawer', title: '算法配置', width: '600px' },
				// 打开表单前把 JSON 对象转成字符串供 textarea 编辑
				beforeOpen: ({ form }: any) => {
					if (form.params_schema && typeof form.params_schema !== 'string') {
						form.params_schema = JSON.stringify(form.params_schema, null, 2);
					}
					if (form.default_params && typeof form.default_params !== 'string') {
						form.default_params = JSON.stringify(form.default_params, null, 2);
					}
				},
			},
			rowHandle: { fixed: 'right', width: 160 },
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
					title: '算法名称',
					search: { show: true },
					type: 'input',
					column: { minWidth: 120 },
					form: { rules: [{ required: true, message: '算法名称必填' }] },
				},
				code: {
					title: '算法标识',
					search: { show: true },
					type: 'input',
					column: { minWidth: 100 },
					form: {
						rules: [{ required: true, message: '算法标识必填' }],
						helper: '唯一标识, 如 darts, 用于路由算法实现',
					},
				},
				category: {
					title: '类别',
					search: { show: true },
					type: 'dict-select',
					dict: dict({
						data: [
							{ value: 'differentiable', label: '可微分搜索', color: 'primary' },
							{ value: 'evolutionary', label: '进化搜索', color: 'success' },
							{ value: 'one_shot', label: '一次性/超网', color: 'warning' },
							{ value: 'reinforcement', label: '强化学习', color: 'danger' },
							{ value: 'other', label: '其他', color: 'info' },
						],
					}),
					column: { minWidth: 110, align: 'center' },
				},
				paper: {
					title: '论文',
					type: 'input',
					column: { minWidth: 220, showOverflowTooltip: true },
				},
				params_schema: {
					title: '参数定义',
					type: 'textarea',
					column: {
						minWidth: 180,
						showOverflowTooltip: true,
						formatter: (context) => JSON.stringify(context.row.params_schema || {}),
					},
					form: {
						component: { props: { rows: 6, placeholder: 'JSON格式, 如 {"epochs": {"label": "轮次", "type": "number", "default": 50}}' } },
						helper: 'JSON格式, 前端据此动态渲染参数表单',
						value: '{}',
					},
				},
				default_params: {
					title: '默认参数',
					type: 'textarea',
					column: {
						minWidth: 160,
						showOverflowTooltip: true,
						formatter: (context) => JSON.stringify(context.row.default_params || {}),
					},
					form: { component: { props: { rows: 4 } }, value: '{}' },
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
					column: { minWidth: 160, showOverflowTooltip: true },
					form: { component: { props: { rows: 2 } } },
				},
			},
		},
	};
};
