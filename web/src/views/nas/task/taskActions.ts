import { ElMessage, ElMessageBox } from 'element-plus';
import * as api from './api';
import type { NasTask } from './types';

export function canSubmitTask(row: NasTask): boolean {
	return (
		['failed', 'cancelled'].includes(row.status) ||
		(row.status === 'pending' && !row.celery_task_id)
	);
}

export function canCancelTask(row: NasTask): boolean {
	return ['pending', 'running'].includes(row.status);
}

export async function submitTask(row: NasTask): Promise<boolean> {
	await api.SubmitTask(row.id);
	ElMessage.success('任务已提交执行');
	return true;
}

export async function cancelTask(row: NasTask): Promise<boolean> {
	const queued = row.status === 'pending';
	await ElMessageBox.confirm(
		queued
			? '确定取消提交吗? 任务将从队列撤回, 不会开始训练。'
			: '确定要取消该任务吗? 运行中的训练无法立即中断, 将在下一检查点停止(通常数秒内)。',
		'提示',
		{ type: 'warning', confirmButtonText: '确定', cancelButtonText: '取消' },
	);
	await api.CancelTask(row.id);
	ElMessage.success(queued ? '已取消提交' : '任务已取消');
	return true;
}

export async function deleteTask(row: NasTask): Promise<boolean> {
	await ElMessageBox.confirm(`确定删除任务「${row.task_name}」吗? 删除后不可恢复。`, '提示', {
		type: 'warning',
		confirmButtonText: '确定',
		cancelButtonText: '取消',
	});
	await api.DelObj(row.id);
	ElMessage.success('删除成功');
	return true;
}

export async function recoverZombieTasks(): Promise<string> {
	const res: any = await api.RecoverTasks();
	const msg = res.msg || '恢复完成';
	ElMessage.success(msg);
	return msg;
}
