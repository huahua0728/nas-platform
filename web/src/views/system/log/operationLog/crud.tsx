import * as api from './api';
import { dict, UserPageQuery, AddReq, DelReq, EditReq, CrudExpose, CreateCrudOptionsProps, CreateCrudOptionsRet } from '@fast-crud/fast-crud';

const ACTION_LABELS: Record<string, string> = {
	task_create: '创建任务',
	task_update: '更新任务',
	task_delete: '删除任务',
	task_submit: '提交搜索',
	task_retrain: '提交重训',
	task_cancel: '取消任务',
	task_export: '导出结果',
	task_failed: '训练失败',
	task_recover: '恢复僵尸任务',
	render_arch: '生成架构图',
	login: '用户登录',
	token: '获取令牌',
	algorithm_manage: '算法管理',
	dataset_manage: '数据集管理',
	other: '系统操作',
};

function formatParams(row: any) {
	if (row.params_summary) return row.params_summary;
	const ctx = row.biz_context;
	if (!ctx || typeof ctx !== 'object') return '';
	const p = ctx.params || {};
	const parts = [
		ctx.algorithm && `算法:${ctx.algorithm}`,
		ctx.dataset && `数据集:${ctx.dataset}`,
		ctx.phase === 'retrain' ? '阶段:重训' : ctx.phase === 'search' ? '阶段:搜索' : '',
		p.epochs != null && `epochs=${p.epochs}`,
		p.batch_size != null && `bs=${p.batch_size}`,
		p.learning_rate != null && `lr=${p.learning_rate}`,
		p.init_channels != null && `channels=${p.init_channels}`,
		p.layers != null && `layers=${p.layers}`,
	];
	return parts.filter(Boolean).join(' | ');
}

function formatSummary(row: any) {
	const text = row.summary_text || row.summary || row.request_msg;
	if (text && !String(text).includes('/api/')) return text;
	return row.action_type_label || ACTION_LABELS[row.action_type] || '-';
}

function formatActionType(row: any) {
	return row.action_type_label || ACTION_LABELS[row.action_type] || row.action_type || '-';
}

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
			request: {
				pageRequest,
				addRequest,
				editRequest,
				delRequest,
			},
			pagination: {
				show: true,
			},
			actionbar: {
				buttons: {
					add: {
						show: false,
					},
				},
			},
			rowHandle: {
				fixed: 'right',
				width: 100,
				buttons: {
					view: {
						type: 'text',
					},
					edit: {
						show: false,
					},
					remove: {
						show: false,
					},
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
							return ((pagination!.currentPage ?? 1) - 1) * pagination!.pageSize + index + 1;
						},
					},
				},
				search: {
					title: '关键词',
					column: { show: false },
					search: {
						show: true,
						component: {
							props: { clearable: true },
							placeholder: '摘要/路径/用户名',
						},
					},
					form: { show: false },
				},
				id: {
					title: '日志ID',
					type: 'text',
					column: { width: 90, align: 'center' },
					form: { disabled: true },
					search: { disabled: true },
				},
				creator_name: {
					title: '用户',
					type: 'text',
					column: { minWidth: 100 },
					form: { disabled: true },
				},
				action_type: {
					title: '操作类型',
					type: 'text',
					column: {
						minWidth: 110,
						formatter: ({ row }: any) => formatActionType(row),
					},
					search: {
						show: true,
						component: { props: { clearable: true }, placeholder: '如 task_submit' },
					},
					form: { disabled: true },
				},
				summary: {
					title: '操作摘要',
					type: 'text',
					column: {
						minWidth: 200,
						showOverflowTooltip: true,
						formatter: ({ row }: any) => formatSummary(row),
					},
					form: {
						disabled: true,
						component: {
							props: { type: 'textarea' },
							autosize: { minRows: 2, maxRows: 6 },
						},
					},
				},
				task_id: {
					title: '任务ID',
					type: 'text',
					column: { width: 90, align: 'center' },
					search: {
						show: true,
						component: { props: { clearable: true } },
					},
					form: { disabled: true },
				},
				params_summary: {
					title: '算法/参数',
					type: 'text',
					column: {
						minWidth: 260,
						showOverflowTooltip: true,
						formatter: ({ row }: any) => formatParams(row),
					},
					form: { show: false },
				},
				status: {
					title: '状态',
					type: 'dict-select',
					dict: dict({
						data: [
							{ value: true, label: '成功', color: 'success' },
							{ value: false, label: '失败', color: 'danger' },
						],
					}),
					column: { width: 80, align: 'center' },
					form: { disabled: true },
					search: { disabled: true },
				},
				error_msg: {
					title: '错误信息',
					type: 'text',
					column: {
						minWidth: 180,
						showOverflowTooltip: true,
						formatter: ({ row }: any) => {
							if (row.error_msg) return row.error_msg;
							if (row.status === false && row.json_result) {
								try {
									const jr = typeof row.json_result === 'string' ? JSON.parse(row.json_result) : row.json_result;
									return jr?.msg || '';
								} catch {
									return row.json_result;
								}
							}
							return '';
						},
					},
					form: {
						disabled: true,
						component: {
							props: { type: 'textarea' },
							autosize: { minRows: 2, maxRows: 8 },
						},
					},
				},
				create_datetime: {
					title: '操作时间',
					type: 'text',
					column: { minWidth: 160 },
					form: { disabled: true },
					search: { disabled: true },
				},
				biz_context: {
					title: '业务上下文',
					type: 'text',
					column: { show: false },
					form: {
						disabled: true,
						component: {
							props: { type: 'textarea' },
							autosize: { minRows: 3, maxRows: 10 },
						},
					},
				},
				request_modular: {
					title: '请求模块',
					type: 'text',
					column: { show: false },
					form: { disabled: true },
				},
				request_path: {
					title: '请求地址',
					type: 'text',
					column: { show: false },
					form: { disabled: true },
				},
				request_method: {
					title: '请求方法',
					type: 'text',
					column: { show: false },
					form: { disabled: true },
				},
				request_body: {
					title: '请求参数',
					type: 'text',
					column: { show: false },
					form: {
						disabled: true,
						component: {
							props: { type: 'textarea' },
							autosize: { minRows: 2, maxRows: 8 },
						},
					},
				},
				request_ip: {
					title: 'IP地址',
					type: 'text',
					column: { show: false },
					form: { disabled: true },
				},
				request_browser: {
					title: '浏览器',
					type: 'text',
					column: { show: false },
					form: { disabled: true },
				},
				request_os: {
					title: '操作系统',
					type: 'text',
					column: { show: false },
					form: { disabled: true },
				},
				response_code: {
					title: '响应码',
					type: 'text',
					column: { show: false },
					form: { disabled: true },
				},
				json_result: {
					title: '返回信息',
					type: 'text',
					column: { show: false },
					form: { disabled: true },
				},
				request_msg: {
					title: '操作说明',
					type: 'text',
					column: { show: false },
					form: { disabled: true },
				},
			},
		},
	};
};
