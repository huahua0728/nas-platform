import { request } from '/@/utils/service';
import { PageQuery, AddReq, DelReq, EditReq, InfoReq } from '@fast-crud/fast-crud';

export const apiPrefix = '/api/nas/task/';
export const metricPrefix = '/api/nas/metric/';
export const resultPrefix = '/api/nas/result/';

export function GetList(query: PageQuery) {
	return request({
		url: apiPrefix,
		method: 'get',
		params: query,
	});
}
export function GetObj(id: InfoReq) {
	return request({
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
// 取消任务
export function CancelTask(id: number) {
	return request({
		url: apiPrefix + id + '/cancel/',
		method: 'post',
		data: {},
	});
}
