import * as api from './api';
import { dict, compute, UserPageQuery, DelReq, CreateCrudOptionsProps, CreateCrudOptionsRet } from '@fast-crud/fast-crud';
import { ElMessage, ElMessageBox } from 'element-plus';

// 任务状态字典
export const statusDict = [
	{ value: 'pending', label: '排队中', color: 'info' },
	{ value: 'running', label: '运行中', color: 'primary' },
	{ value: 'success', label: '成功', color: 'success' },
	{ value: 'failed', label: '失败', color: 'danger' },
	{ value: 'cancelled', label: '已取消', color: 'warning' },
];

// 任务阶段字典: 架构搜索 / 重训评估
export const phaseDict = [
	{ value: 'search', label: '架构搜索', color: 'primary' },
	{ value: 'retrain', label: '重训评估', color: 'success' },
];

export const createCrudOptions = function ({ crudExpose, context }: CreateCrudOptionsProps): CreateCrudOptionsRet {
	const pageRequest = async (query: UserPageQuery) => {
		return await api.GetList(query);
	};
	const delRequest = async ({ row }: DelReq) => {
		return await api.DelObj(row.id);
	};

	return {
		crudOptions: {
			request: {
				pageRequest,
				delRequest,
			},
			pagination: {
				show: true,
			},
			actionbar: {
				buttons: {
					add: { show: false },
					create: {
						text: '创建NAS任务',
						type: 'primary',
						//@ts-ignore
						click: () => context!.openCreate(),
					},
					compare: {
						text: '结果对比',
						type: 'success',
						//@ts-ignore
						click: () => context!.openCompare(),
					},
					refresh: {
						text: '刷新',
						//@ts-ignore
						click: () => crudExpose!.doRefresh(),
					},
					autoHint: {
						text: '有任务运行中, 列表自动刷新…',
						type: 'text',
						class: { 'auto-refresh-hint': true },
						// 仅存在活动任务时显示
						show: compute(() => !!context!.autoRefreshing?.value),
					},
					recover: {
						text: '恢复僵尸任务',
						type: 'text',
						tooltip: { placement: 'top', content: '服务异常重启后, 将心跳超时的运行中任务标记为失败, 便于重新提交' },
						//@ts-ignore
						click: async () => {
							const res: any = await api.RecoverTasks();
							ElMessage.success(res.msg || '恢复完成');
							crudExpose!.doRefresh();
						},
					},
				},
			},
			rowHandle: {
				fixed: 'right',
				width: 400,
				buttons: {
					view: { show: false },
					edit: { show: false },
					remove: {
						iconRight: 'Delete',
						type: 'text',
					},
					submit: {
						text: '提交',
						type: 'text',
						tooltip: { placement: 'top', content: '提交执行该任务' },
						// 仅 排队/失败/已取消 状态可提交
						show: compute((ctx: any) => ['pending', 'failed', 'cancelled'].includes(ctx.row.status)),
						//@ts-ignore
						click: async (ctx: any) => {
							await api.SubmitTask(ctx.row.id);
							ElMessage.success('任务已提交执行');
							crudExpose!.doRefresh();
						},
					},
					cancel: {
						text: '取消',
						type: 'text',
						tooltip: { placement: 'top', content: '取消运行中的任务' },
						// 仅 运行中 状态可取消
						show: compute((ctx: any) => ['running'].includes(ctx.row.status)),
						//@ts-ignore
						click: async (ctx: any) => {
							await ElMessageBox.confirm('确定要取消该任务吗?', '提示', { type: 'warning' });
							await api.CancelTask(ctx.row.id);
							ElMessage.success('任务已取消');
							crudExpose!.doRefresh();
						},
					},
					retrain: {
						text: '重训',
						type: 'text',
						tooltip: { placement: 'top', content: '按搜索出的架构从头重训, 以测试集精度评估架构' },
						// 已有搜索结果(架构)且非运行中时可发起重训
						show: compute((ctx: any) => !!ctx.row.has_genotype && !['pending', 'running'].includes(ctx.row.status)),
						//@ts-ignore
						click: (ctx: any) => {
							context!.openRetrain(ctx.row);
						},
					},
				custom: {
					text: '详情',
					type: 'text',
					tooltip: { placement: 'top', content: '查看训练详情与结果' },
					//@ts-ignore
					click: (ctx: any) => {
						context!.openDetail(ctx.row);
					},
				},
				logs: {
					text: '日志',
					type: 'text',
					tooltip: { placement: 'top', content: '实时查看训练日志' },
					//@ts-ignore
					click: (ctx: any) => {
						context!.openLog(ctx.row);
					},
				},
				compare: {
					text: '对比',
					type: 'text',
					tooltip: { placement: 'top', content: '以该任务为基准, 打开多任务结果对比' },
					//@ts-ignore
					click: (ctx: any) => {
						context!.openCompare([ctx.row.id]);
					},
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
							// @ts-ignore
							return ((pagination.currentPage ?? 1) - 1) * pagination.pageSize + index + 1;
						},
					},
				},
				task_name: {
					title: '任务名称',
					search: { show: true, component: { props: { clearable: true }, placeholder: '输入名称模糊搜索' } },
					column: { minWidth: 150 },
					form: { show: false },
				},
				algorithm_name: {
					title: '算法',
					type: 'text',
					column: { minWidth: 100, align: 'center' },
					form: { show: false },
				},
				dataset_name: {
					title: '数据集',
					type: 'text',
					column: { minWidth: 100, align: 'center' },
					form: { show: false },
				},
				status: {
					title: '状态',
					search: { show: true },
					type: 'dict-select',
					dict: dict({ data: statusDict }),
					column: { minWidth: 90, align: 'center' },
					form: { show: false },
				},
				current_phase: {
					title: '阶段',
					type: 'dict-select',
					dict: dict({ data: phaseDict }),
					column: { minWidth: 100, align: 'center' },
					form: { show: false },
				},
				progress: {
					title: '进度',
					type: 'text',
					column: {
						minWidth: 140,
						component: {
							name: 'el-progress',
							props: {
								percentage: (row: any) => Math.round(row.progress || 0),
								status: (row: any) => (row.status === 'success' ? 'success' : row.status === 'failed' ? 'exception' : undefined),
							},
						},
					},
					form: { show: false },
				},
				epoch_info: {
					title: '轮次',
					type: 'text',
					column: {
						minWidth: 90,
						align: 'center',
						formatter: (context) => {
							const row = context.row;
							return `${row.current_epoch || 0} / ${row.total_epochs || 0}`;
						},
					},
					form: { show: false },
				},
				creator_name: {
					title: '创建人',
					type: 'text',
					column: { minWidth: 90, align: 'center' },
					form: { show: false },
				},
				create_datetime: {
					title: '创建时间',
					type: 'text',
					column: { minWidth: 150, align: 'center' },
					form: { show: false },
				},
			},
		},
	};
};
