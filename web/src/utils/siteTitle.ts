/** 站点品牌标题展示: 统一 Nas/nas 为 NAS */
export function formatSiteTitle(title?: string | null, fallback = 'NAS算法平台'): string {
	const text = String(title || fallback).trim();
	return text.replace(/Nas(?=算法)/g, 'NAS');
}
