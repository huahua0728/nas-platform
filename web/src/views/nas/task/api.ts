import { request } from '/@/utils/service';
import { PageQuery, AddReq, DelReq, EditReq, InfoReq } from '@fast-crud/fast-crud';
import type { BaselineCompareResponse, NasMetric, NasResult, NasTask } from './types';

export type { BaselineCompareResponse, NasMetric, NasResult, NasTask };

export const apiPrefix = '/api/nas/task/';
export const metricPrefix = '/api/nas/metric/';
export const resultPrefix = '/api/nas/result/';
export const experimentPrefix = '/api/nas/experiment/';

export function GetList(query: PageQuery) {
	return request({
		url: apiPrefix,
		method: 'get',
		params: query,
	});
}
export function GetObj(id: number) {
	return request<{ data: NasTask }>({
		url: apiPrefix + id + '/',
		method: 'get',
	});
}
export function AddObj(obj: AddReq) {
	return request({
		url: apiPrefix,
		method: 'post',
		data: obj,
	});
}
export function UpdateObj(obj: EditReq) {
	return request({
		url: apiPrefix + obj.id + '/',
		method: 'put',
		data: obj,
	});
}
export function DelObj(id: DelReq) {
	return request({
		url: apiPrefix + id + '/',
		method: 'delete',
		data: { id },
	});
}
// 查询某任务的训练指标(训练曲线数据)
export function GetMetrics(taskId: number) {
	return request({
		url: metricPrefix,
		method: 'get',
		params: { task: taskId, limit: 999 },
	});
}
// 查询某任务的最终搜索结果
export function GetResult(taskId: number) {
	return request({
		url: resultPrefix,
		method: 'get',
		params: { task: taskId },
	});
}
// 提交任务执行
export function SubmitTask(id: number) {
	return request({
		url: apiPrefix + id + '/submit/',
		method: 'post',
		data: {},
	});
}
// 提交重训评估(按搜索出的架构从头训练, 以测试集精度评估架构)
export function RetrainTask(id: number, params: Record<string, any>) {
	return request({
		url: apiPrefix + id + '/retrain/',
		method: 'post',
		data: { params },
	});
}
// 取消任务
export function CancelTask(id: number) {
	return request({
		url: apiPrefix + id + '/cancel/',
		method: 'post',
		data: {},
	});
}
// 手动恢复僵尸任务(服务异常重启后, 将心跳超时的运行中任务标记为失败)
export function RecoverTasks() {
	return request({
		url: apiPrefix + 'recover/',
		method: 'post',
		data: {},
	});
}
// 增量读取任务训练日志(offset为上次读取的字节偏移, 返回新增内容与finished状态)
export function GetLogs(id: number, offset: number) {
	return request({
		url: apiPrefix + id + '/logs/',
		method: 'get',
		params: { offset },
	});
}
// 活动任务计数与 id 列表(排队中+运行中), 供列表按行增量更新
export function GetDashboardSummary() {
	return request({
		url: apiPrefix + 'dashboard/',
		method: 'get',
		timeout: 15000,
	});
}

export function GetActiveCount() {
	return request({
		url: apiPrefix + 'active/',
		method: 'get',
		timeout: 15000,
		silent: true,
	});
}
export function GetWorkerStatus() {
	return request({
		url: apiPrefix + 'worker_status/',
		method: 'get',
		timeout: 15000,
		silent: true,
	});
}
export function GetPlatformHealth() {
	return request({
		url: apiPrefix + 'health/',
		method: 'get',
		timeout: 15000,
		silent: true,
	});
}
export function DownloadTaskLog(id: number) {
	return request({
		url: apiPrefix + id + '/download_log/',
		method: 'get',
		responseType: 'blob',
		timeout: 60000,
	});
}
export function ExportTask(id: number) {
	return request({
		url: apiPrefix + id + '/export/',
		method: 'get',
		responseType: 'blob',
		timeout: 30000,
	});
}
/** 同数据集 DARTS vs RSPS baseline 对比 */
export function GetBaselineCompare(taskId: number) {
	return request<{ data: BaselineCompareResponse }>({
		url: apiPrefix + taskId + '/compare_baseline/',
		method: 'get',
		timeout: 15000,
	});
}
// (重新)生成某条结果的架构可视化图
export function RenderArch(resultId: number) {
	return request({
		url: resultPrefix + resultId + '/render_arch/',
		method: 'post',
		data: {},
	});
}

/** 多任务 Pareto 前沿 (最小化 100/acc, params, flops) */
export function ParetoCompare(taskIds: number[]) {
	return request({
		url: apiPrefix + 'pareto_compare/',
		method: 'post',
		data: { task_ids: taskIds },
	});
}

export function CreateExperiment(data: Record<string, unknown>) {
	return request({
		url: experimentPrefix,
		method: 'post',
		data,
	});
}

export function BatchSubmitExperiment(groupId: number) {
	return request({
		url: experimentPrefix + groupId + '/batch_submit/',
		method: 'post',
		data: {},
	});
}

export function GetExperimentSummary(groupId: number) {
	return request({
		url: experimentPrefix + groupId + '/summary/',
		method: 'get',
	});
}
