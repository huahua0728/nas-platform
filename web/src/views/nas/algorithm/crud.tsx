import * as api from './api';
import { dict, compute, UserPageQuery, AddReq, DelReq, EditReq, CreateCrudOptionsProps, CreateCrudOptionsRet } from '@fast-crud/fast-crud';
import ParamsPreview from './components/ParamsPreview.vue';
import SchemaEditor from './components/SchemaEditor.vue';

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
			form: {
				wrapper: { is: 'el-drawer', title: '算法配置', size: '900px' },
				// 收窄标签宽度, 内容整体左移
				labelWidth: '80px',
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
					search: { show: true, component: { props: { clearable: true }, placeholder: '输入名称模糊搜索' } },
					column: { minWidth: 120 },
					form: { rules: [{ required: true, message: '算法名称必填' }] },
				},
				code: {
					title: '算法标识',
					search: { show: true, component: { props: { clearable: true }, placeholder: '输入标识模糊搜索' } },
					column: { minWidth: 100 },
					form: {
						rules: [{ required: true, message: '算法标识必填' }],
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
					// 表单中与状态同行且排在状态前
					form: { order: 7 },
				},
				paper: {
					title: '论文',
					type: 'input',
					column: { minWidth: 220, showOverflowTooltip: true },
					form: { col: { span: 24 } },
				},
				params_schema: {
					title: '参数定义',
					type: 'textarea',
					column: {
						minWidth: 180,
						showOverflowTooltip: true,
						// 列表只显示中文标签摘要, 悬浮看全部, 编辑抽屉里维护完整JSON
						formatter: (context) => {
							const schema = context.row.params_schema || {};
							const labels = Object.values(schema)
								.map((v: any) => v?.label)
								.filter(Boolean);
							return labels.length ? `${labels.join('、')} (共${labels.length}项)` : '-';
						},
					},
					// 参数定义可视化编辑: 增删参数并设置标签/类型/默认值
					form: {
						col: { span: 24 },
						component: {
							name: SchemaEditor,
							props: compute(({ form }: any) => ({
								// 默认值同步回调: 新参数取schema默认值, 已有参数保留面板中改过的值
								syncDefaults: (defaults: any) => {
									const existing = form.default_params || {};
									const merged: any = {};
									Object.keys(defaults).forEach((k) => {
										merged[k] = existing[k] !== undefined ? existing[k] : defaults[k];
									});
									form.default_params = merged;
								},
							})),
						},
					},
				},
				retrain_params_schema: {
					title: '重训参数定义',
					type: 'textarea',
					column: {
						minWidth: 180,
						showOverflowTooltip: true,
						formatter: (context) => {
							const schema = context.row.retrain_params_schema || {};
							const labels = Object.values(schema)
								.map((v: any) => v?.label)
								.filter(Boolean);
							return labels.length ? `${labels.join('、')} (共${labels.length}项)` : '-';
						},
					},
					form: {
						col: { span: 24 },
						helper: '重训评估阶段的参数(轮次/通道/设备等), 与搜索参数分开维护',
						component: { name: SchemaEditor },
					},
				},
				default_params: {
					title: '默认参数',
					column: {
						minWidth: 200,
						showOverflowTooltip: true,
						// 用参数定义的中文标签配对默认值展示
						formatter: (context) => {
							const schema = context.row.params_schema || {};
							const params = context.row.default_params || {};
							const pairs = Object.entries(params).map(([k, v]) => `${(schema as any)[k]?.label || k}=${v}`);
							return pairs.length ? pairs.join('、') : '-';
						},
					},
					// 表单中以只读面板预览默认参数, 独占整行
					form: {
						col: { span: 24 },
						component: {
							name: ParamsPreview,
							props: compute(({ form }: any) => ({ schema: form.params_schema })),
						},
					},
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
					// 表单中排在类别之后
					form: { value: true, order: 8 },
				},
				description: {
					title: '描述',
					type: 'textarea',
					column: { minWidth: 160, showOverflowTooltip: true },
					form: { col: { span: 24 }, component: { props: { rows: 3 } } },
				},
			},
		},
	};
};
