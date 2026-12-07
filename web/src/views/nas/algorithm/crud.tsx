import * as api from './api';
import { dict, compute, UserPageQuery, AddReq, DelReq, EditReq, CreateCrudOptionsProps, CreateCrudOptionsRet } from '@fast-crud/fast-crud';
import { ElMessageBox } from 'element-plus';
import ParamsPreview from './components/ParamsPreview.vue';
import SchemaEditor from './components/SchemaEditor.vue';
import { formatDefaultParamsSummary, formatSchemaSummary } from './paramDisplay';
import { truncateCellColumn } from '../shared/tableTruncateColumn';

function normalizeAlgorithmCode(code: string) {
	return (code || '').trim().toLowerCase().replace(/-/g, '_');
}

function defaultEntry(code: string) {
	const normalized = normalizeAlgorithmCode(code);
	return normalized ? `nas.algorithms.${normalized}.runner` : '';
}

function showScaffoldGuide(meta: any) {
	if (!meta) return;
	const steps: string[] = meta.next_steps || [];
	const body = steps.length ? steps.map((s, i) => `${i + 1}. ${s}`).join('\n') : 'runner 脚手架已就绪, 请编辑实现训练逻辑。';
	return ElMessageBox.alert(body, '算法创建成功', {
		type: 'success',
		confirmButtonText: '知道了',
		customClass: 'nas-scaffold-guide',
	});
}

export const createCrudOptions = function ({ crudExpose }: CreateCrudOptionsProps): CreateCrudOptionsRet {
	const pageRequest = async (query: UserPageQuery) => {
		const params = { ...query } as Record<string, any>;
		if (params.keyword) {
			params.search = params.keyword;
			delete params.keyword;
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
		const payload = { ...form };
		if (!payload.entry && payload.code) {
			payload.entry = defaultEntry(payload.code);
		}
		const res: any = await api.AddObj(payload);
		await showScaffoldGuide(res?.data?.scaffold_meta);
		return res;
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
						const name = row?.name || row?.code || '该算法';
						await ElMessageBox.confirm(`确定删除算法「${name}」吗？删除后不可恢复。`, '确认删除', {
							type: 'warning',
							confirmButtonText: '确认',
							cancelButtonText: '取消',
						});
					},
				},
			},
			form: {
				wrapper: { is: 'el-drawer', title: '算法配置', size: '900px' },
				// 收窄标签宽度, 内容整体左移
				labelWidth: '80px',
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
					title: '算法名称',
					search: { show: false },
					column: { minWidth: 120 },
					form: { rules: [{ required: true, message: '算法名称必填' }] },
				},
				code: {
					title: '算法标识',
					search: { show: false },
					column: { minWidth: 100 },
					form: {
						rules: [{ required: true, message: '算法标识必填' }],
						helper: compute(({ mode }: any) =>
							mode === 'add'
								? '算法唯一标识符，仅允许使用小写字母/数字/下划线，创建后无法修改'
								: '',
						),
						component: {
							props: compute(({ form, mode }: any) => ({
								placeholder: mode === 'add' ? '如 darts、rsps' : '',
								clearable: mode === 'add' || mode === 'search',
								disabled: mode === 'edit' || mode === 'view',
								onInput: (val: string) => {
									if (mode === 'add') {
										form.entry = defaultEntry(val);
									}
								},
							})),
						},
					},
				},
				category: {
					title: '类别',
					search: { show: false },
					type: 'dict-select',
					dict: dict({
						data: [
							{ value: 'differentiable', label: '可微分搜索', color: 'primary' },
							{ value: 'evolutionary', label: '进化搜索', color: 'success' },
							{ value: 'bayesian', label: '贝叶斯优化', color: 'primary' },
							{ value: 'predictor', label: '预测器搜索', color: 'warning' },
							{ value: 'one_shot', label: '一次性/超网', color: 'warning' },
							{ value: 'reinforcement', label: '强化学习', color: 'danger' },
							{ value: 'rl', label: '强化学习', color: 'danger' },
							{ value: 'zero_cost', label: '零成本代理', color: 'info' },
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
				entry: {
					title: '运行入口',
					column: { minWidth: 200, showOverflowTooltip: true },
					form: {
						col: { span: 24 },
						show: compute(({ mode }: any) => mode !== 'add'),
						rules: [{ required: true, message: '运行入口必填' }],
						component: {
							props: compute(({ mode }: any) => ({
								disabled: mode !== 'add',
							})),
						},
					},
				},
				params_schema: {
					title: '参数定义',
					type: 'textarea',
					column: truncateCellColumn({
						width: 150,
						lines: 1,
						getText: (row) => formatSchemaSummary(row.params_schema),
					}),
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
					column: truncateCellColumn({
						width: 150,
						lines: 1,
						getText: (row) => formatSchemaSummary(row.retrain_params_schema),
					}),
					form: {
						col: { span: 24 },
						helper: '重训评估阶段的参数(轮次/通道/设备等), 与搜索参数分开维护',
						component: { name: SchemaEditor },
					},
				},
				default_params: {
					title: '默认参数',
					column: truncateCellColumn({
						width: 180,
						lines: 1,
						getText: (row) => formatDefaultParamsSummary(row),
					}),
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
					search: { show: false },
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
					column: truncateCellColumn({
						width: 160,
						lines: 2,
						getText: (row) => row.description || '',
					}),
					form: { col: { span: 24 }, component: { props: { rows: 3 } } },
				},
			},
		},
	};
};
