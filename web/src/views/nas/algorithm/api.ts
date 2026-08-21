import { request } from '/@/utils/service';
import { PageQuery } from '@fast-crud/fast-crud';

export const apiPrefix = '/api/nas/algorithm/';

export function GetList(query: PageQuery) {
	return request({
		url: apiPrefix,
		method: 'get',
		params: query,
	});
}
export function GetAll() {
	return request({
		url: apiPrefix,
		method: 'get',
		params: { limit: 999 },
	});
}
export function GetObj(id: any) {
	return request({
		url: apiPrefix + id + '/',
		method: 'get',
	});
}
export function AddObj(obj: any) {
	return request({
		url: apiPrefix,
		method: 'post',
		data: obj,
	});
}
export function UpdateObj(obj: any) {
	return request({
		url: apiPrefix + obj.id + '/',
		method: 'put',
		data: obj,
	});
}
export function DelObj(id: any) {
	return request({
		url: apiPrefix + id + '/',
		method: 'delete',
		data: { id },
	});
}
