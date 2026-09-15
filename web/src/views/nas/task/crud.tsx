import * as api from './api';
import { GetAll as GetAlgorithms } from '../algorithm/api';
import {
	dict,
	compute,
	UserPageQuery,
	DelReq,
	CreateCrudOptionsProps,
	CreateCrudOptionsRet,
} from '@fast-crud/fast-crud';
import { ElMessage, ElMessageBox } from 'element-plus';
import { taskSupportsRetrain } from './capabilities';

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
					experiment: {
						text: '实验组',
						type: 'warning',
						//@ts-ignore
						click: () => context!.openExperiment(),
					},
					refresh: {
						text: '刷新',
						//@ts-ignore
						click: () => crudExpose!.doRefresh(),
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
						// 失败/已取消可重提; 排队但从未入队(无celery_task_id)也可提交
						show: compute(
							(ctx: any) =>
								['failed', 'cancelled'].includes(ctx.row.status) ||
								(ctx.row.status === 'pending' && !ctx.row.celery_task_id),
						),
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
						tooltip: {
							placement: 'top',
							content:
								'取消排队或运行中的任务; 排队中会从队列撤回。运行中任务无法立即中断 GPU 计算, 将在下一检查点(约数 batch)停止。',
						},
						show: compute((ctx: any) => ['pending', 'running'].includes(ctx.row.status)),
						//@ts-ignore
						click: async (ctx: any) => {
							const queued = ctx.row.status === 'pending';
							await ElMessageBox.confirm(
								queued
									? '确定取消提交吗? 任务将从队列撤回, 不会开始训练。'
									: '确定要取消该任务吗? 运行中的训练无法立即中断, 将在下一检查点停止(通常数秒内)。',
								'提示',
								{ type: 'warning', confirmButtonText: '确定', cancelButtonText: '取消' },
							);
							await api.CancelTask(ctx.row.id);
							ElMessage.success(queued ? '已取消提交' : '任务已取消');
							crudExpose!.doRefresh();
						},
					},
					retrain: {
						text: '重训',
						type: 'text',
						tooltip: { placement: 'top', content: '按搜索出的架构重训; 默认跟搜索同一档, 可改' },
						show: compute(
							(ctx: any) => taskSupportsRetrain(ctx.row) && !['pending', 'running'].includes(ctx.row.status),
						),
						//@ts-ignore
						click: (ctx: any) => {
							context!.openRetrain(ctx.row);
						},
					},
					detail: {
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
				algorithm_code: {
					title: '算法',
					search: { show: true },
					type: 'dict-select',
					dict: dict({
						getData: async () => {
							const res: any = await GetAlgorithms();
							return (res.data || []).filter((a: any) => a.status !== false);
						},
						value: 'code',
						label: 'name',
					}),
					column: {
						minWidth: 160,
						align: 'center',
						formatter: (context) => context.row.algorithm_name || context.row.algorithm_code || '-',
					},
					form: { show: false },
				},
				algorithm_name: {
					title: '算法名称',
					type: 'text',
					column: { show: false },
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
				search_acc: {
					title: '搜索acc(%)',
					type: 'text',
					column: {
						minWidth: 110,
						align: 'center',
						formatter: (context) => (context.row.search_acc != null ? context.row.search_acc : '-'),
					},
					form: { show: false },
				},
				eval_acc: {
					title: '重训acc(%)',
					type: 'text',
					column: {
						minWidth: 110,
						align: 'center',
						formatter: (context) => (context.row.eval_acc != null ? context.row.eval_acc : '未重训'),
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
							const total = row.phase_total_epochs || row.total_epochs || 0;
							return `${row.current_epoch || 0} / ${total}`;
						},
					},
					form: { show: false },
				},
				creator_name: {
					title: '创建人',
					type: 'text',
					column: { minWidth: 100, align: 'center' },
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
